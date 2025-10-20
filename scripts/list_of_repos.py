#!/usr/bin/env python3

import subprocess
import re
import sys
import argparse
from datetime import datetime, timezone
import os
import signal

from gh_api_utils import clear_cache, get_github_data

IGNORE_USERS = [
    'bmstu-software-engineering',
    'STUD-IT-team',
    'bmstu-itstech',
]

def iu7_repository_name(repo_name) -> bool:
    """Проверяет, есть ли у пользователя репозиторий с 'iu7' в названии"""
    pattern = re.compile(r'(iu7|ics7|cs7|bmstu)', re.IGNORECASE)
    return pattern.search(repo_name) is not None


def parse_date(date_str):
    """Преобразует строку даты в объект datetime"""
    try:
        # Поддерживаем несколько форматов даты
        formats = [
            '%Y-%m-%d',      # 2021-01-01
            '%d.%m.%Y',      # 01.01.2021
            '%d/%m/%Y',      # 01/01/2021
            '%Y-%m-%dT%H:%M:%SZ'  # ISO формат с GitHub
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
                
        raise ValueError(f"Неподдерживаемый формат даты: {date_str}")
    except Exception as e:
        raise ValueError(f"Ошибка при парсинге даты '{date_str}': {str(e)}")


def check_gh_installed():
    """Проверяет установлен ли GitHub CLI (gh)"""
    try:
        subprocess.run(["gh", "--version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False


def check_gh_auth():
    """Проверяет авторизован ли пользователь в GitHub CLI"""
    try:
        subprocess.run(["gh", "auth", "status"], capture_output=True, check=True)
        return True
    except subprocess.CalledProcessError:
        return False


def extract_username(input_str):
    """Извлекает имя пользователя из различных форматов"""
    # Удаляем лишние пробелы
    input_str = input_str.strip()
    
    # Проверяем различные форматы
    github_url_pattern = r"^https?://github\.com/([^/]+)/?$"
    github_domain_pattern = r"^github\.com/([^/]+)/?$"
    at_username_pattern = r"^@(.+)$"
    
    result = None
    if re.match(github_url_pattern, input_str):
        result = re.match(github_url_pattern, input_str).group(1)
    elif re.match(github_domain_pattern, input_str):
        result = re.match(github_domain_pattern, input_str).group(1)
    elif re.match(at_username_pattern, input_str):
        result = re.match(at_username_pattern, input_str).group(1)
    else:
        # Предполагаем, что это просто имя пользователя
        result = input_str.split(' ')[0]

    return result


def get_user_repos_with_details(username, after_date=None, before_date=None):
    """
    Получает список репозиториев пользователя с деталями
    
    Args:
        username: Имя пользователя GitHub
        after_date: Дата, после которой учитываются обновления (pushed_at)
        before_date: Дата, до которой учитываются обновления (pushed_at)
        
    Returns:
        Список кортежей (full_name, pushed_at, description)
    """
    command = ["gh", "api", f"/users/{username}/repos", "--paginate"]
    data = get_github_data(command)
    
    if data is None:
        return []

    result = []
    for repo in data:
        full_name = repo.get("full_name", "")
        pushed_at_str = repo.get("pushed_at", "")
        description = repo.get("description", "")
        
        # Фильтруем по названию (iu7/ics7/bmstu)
        if not iu7_repository_name(full_name):
            continue
            
        # Если заданы даты, проверяем pushed_at
        if (after_date or before_date) and pushed_at_str:
            try:
                pushed_at = parse_date(pushed_at_str)
                if after_date and pushed_at <= after_date:
                    continue  # Пропускаем репозитории обновленные до или в after_date
                if before_date and pushed_at >= before_date:
                    continue  # Пропускаем репозитории обновленные после или в before_date
            except ValueError:
                # В случае ошибки парсинга даты, включаем репозиторий в результат
                pass
                
        result.append((full_name, pushed_at_str, description))
    
    return result


class DynamicFileWriter:
    """Класс для динамической записи в файл с обработкой сигналов"""
    def __init__(self, filename):
        self.filename = filename
        self.file = open(filename, 'w')
        self.repos_count = 0
        self.start_time = datetime.now()
        self.setup_signal_handlers()
        self.write_header()
    
    def setup_signal_handlers(self):
        """Настраивает обработчики сигналов для корректного завершения"""
        signal.signal(signal.SIGINT, self.handle_signal)
        signal.signal(signal.SIGTERM, self.handle_signal)
    
    def handle_signal(self, sig, frame):
        """Обрабатывает сигналы прерывания"""
        self.write_footer(interrupted=True)
        self.close()
        sys.exit(1)
    
    def write_header(self):
        """Записывает заголовок файла"""
        cmd_line = f"python {' '.join(sys.argv)}"
        current_time = self.start_time.strftime('%Y-%m-%d %H:%M:%S')
        
        self.file.write(f"# Списки репозиториев GitHub\n")
        self.file.write(f"# Дата и время запуска: {current_time}\n")
        self.file.write(f"# Команда запуска: {cmd_line}\n")
        self.file.write(f"# Процесс выполнения (динамический вывод):\n\n")
        self.file.flush()
    
    def write_user_header(self, username, input_line):
        """Записывает информацию о пользователе"""
        current_time = datetime.now().strftime('%H:%M:%S')
        self.file.write(f"# [{current_time}] Обработка пользователя: {username} (из входных данных: {input_line})\n")
        self.file.flush()
    
    def write_user_result(self, username, repos_details):
        """
        Записывает результаты для пользователя
        
        Args:
            username: Имя пользователя
            repos_details: Список кортежей (full_name, pushed_at, description)
        """
        if not repos_details:
            self.file.write(f"# У пользователя {username} нет подходящих репозиториев\n\n")
        else:
            self.file.write(f"# Найдено {len(repos_details)} подходящих репозиториев для {username}:\n")
            for repo_name, pushed_at, description in repos_details:
                # Форматируем вывод репозитория с датой обновления
                pushed_at_info = f" (обновлен: {pushed_at})" if pushed_at else ""
                desc_info = f" - {description}" if description else ""
                
                self.file.write(f"{repo_name}{pushed_at_info}{desc_info}\n")
                self.repos_count += 1
            self.file.write("\n")
        self.file.flush()
    
    def write_footer(self, interrupted=False):
        """Записывает завершающую информацию"""
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        self.file.write("\n" + "=" * 50 + "\n")
        if interrupted:
            self.file.write("# Выполнение было прервано пользователем\n")
        else:
            self.file.write("# Выполнение завершено\n")
        self.file.write(f"# Всего найдено репозиториев: {self.repos_count}\n")
        self.file.write(f"# Время выполнения: {duration}\n")
        self.file.write(f"# Дата и время завершения: {end_time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        self.file.flush()
    
    def write_progress(self, current, total):
        """Записывает информацию о прогрессе"""
        progress = (current / total) * 100
        current_time = datetime.now().strftime('%H:%M:%S')
        self.file.write(f"# [{current_time}] Прогресс: {current}/{total} ({progress:.1f}%)\n")
        self.file.flush()
    
    def close(self):
        """Закрывает файл"""
        if not self.file.closed:
            self.file.close()


def process_input(input_lines, output_file=None, after_date=None, before_date=None):
    """
    Обрабатывает входные данные и получает репозитории
    
    Args:
        input_lines: Список строк с именами пользователей
        output_file: Файл для вывода результатов
        after_date: Дата, после которой учитываются обновления (pushed_at)
        before_date: Дата, до которой учитываются обновления (pushed_at)
    """
    all_repos = []
    
    # Создаем файловый писатель, если указан файл вывода
    file_writer = None
    if output_file:
        file_writer = DynamicFileWriter(output_file)
        
        # Добавляем информацию о фильтрации по дате
        if after_date and before_date:
            file_writer.file.write(f"# Фильтр: только репозитории, обновленные после {after_date.strftime('%Y-%m-%d')} и до {before_date.strftime('%Y-%m-%d')}\n\n")
        elif after_date:
            file_writer.file.write(f"# Фильтр: только репозитории, обновленные после {after_date.strftime('%Y-%m-%d')}\n\n")
        elif before_date:
            file_writer.file.write(f"# Фильтр: только репозитории, обновленные до {before_date.strftime('%Y-%m-%d')}\n\n")
        file_writer.file.flush()
    
    # Фильтруем пустые строки и комментарии
    filtered_lines = [line.strip() for line in input_lines if line.strip() and not line.strip().startswith('#')]
    total_lines = len(filtered_lines)
    
    for i, line in enumerate(filtered_lines, 1):
        # Извлекаем имя пользователя
        username = extract_username(line)
        if username in IGNORE_USERS:
            print(f"  Пропускаем пользователя {username} (из входных данных: {line})", file=sys.stderr)
            continue
        
        if not username:
            print(f"Предупреждение: Не удалось извлечь имя пользователя из: '{line}'", file=sys.stderr)
            continue
        
        print(f"Получаем репозитории пользователя: {username} (из входных данных: {line})", file=sys.stderr)
        if after_date and before_date:
            print(f"  Фильтр: только репозитории, обновленные после {after_date.strftime('%Y-%m-%d')} и до {before_date.strftime('%Y-%m-%d')}", file=sys.stderr)
        elif after_date:
            print(f"  Фильтр: только репозитории, обновленные после {after_date.strftime('%Y-%m-%d')}", file=sys.stderr)
        elif before_date:
            print(f"  Фильтр: только репозитории, обновленные до {before_date.strftime('%Y-%m-%d')}", file=sys.stderr)
        
        # Если есть файловый писатель, записываем информацию о пользователе
        if file_writer:
            file_writer.write_user_header(username, line)
        
        # Получаем список репозиториев пользователя с деталями
        repos_details = get_user_repos_with_details(username, after_date, before_date)
        
        # Получаем только имена репозиториев для stdout и подсчета
        repos_names = [repo[0] for repo in repos_details]

        if not repos_names:
            print(f"  → У пользователя {username} нет подходящих репозиториев", file=sys.stderr)
        else:
            print(f"  → Найдено {len(repos_names)} подходящих репозиториев", file=sys.stderr)
            all_repos.extend(repos_names)
        
        # Если есть файловый писатель, записываем результаты
        if file_writer:
            file_writer.write_user_result(username, repos_details)
            
            # Записываем прогресс каждые 5 пользователей или на последнем пользователе
            if i % 5 == 0 or i == total_lines:
                file_writer.write_progress(i, total_lines)
        
        print("", file=sys.stderr)  # Пустая строка для читаемости
    
    # Выводим все репозитории в stdout
    for repo in all_repos:
        print(repo)
    
    # Записываем завершающую информацию и закрываем файл
    if file_writer:
        file_writer.write_footer()
        file_writer.close()
        print(f"Результаты сохранены в файл: {output_file}", file=sys.stderr)
    
    # Выводим статистику
    print("========================================", file=sys.stderr)
    print(f"Всего найдено репозиториев: {len(all_repos)}", file=sys.stderr)
    
    return all_repos


def main():
    parser = argparse.ArgumentParser(description='Получение списка репозиториев пользователей GitHub')
    parser.add_argument('--input', '-i', help='Файл со списком пользователей GitHub')
    parser.add_argument('--output', '-o', help='Файл для сохранения результатов (по умолчанию: {input-file}-repos.txt)')
    parser.add_argument('--clear-cache', action='store_true', help='Очистить кэш перед выполнением')
    parser.add_argument('--after-date', help='Учитывать только репозитории, обновленные после указанной даты (YYYY-MM-DD)')
    parser.add_argument('--before-date', help='Учитывать только репозитории, обновленные до указанной даты (YYYY-MM-DD)')
    parser.add_argument('users', nargs='*', help='Список пользователей GitHub (если не указан файл)')
    
    args = parser.parse_args()
    
    # Если указан входной файл, но не указан выходной, создаем выходной файл по умолчанию
    if args.input and not args.output:
        # Убираем расширение из входного файла и добавляем -repos.txt
        base_name = os.path.splitext(args.input)[0]
        args.output = f"{base_name}-repos.txt"
    
    # Проверка наличия gh cli
    if not check_gh_installed():
        print("Ошибка: GitHub CLI (gh) не установлен!", file=sys.stderr)
        print("Установите его с https://cli.github.com/", file=sys.stderr)
        return 1
    
    # Проверка авторизации в gh
    if not check_gh_auth():
        print("Ошибка: Вы не авторизованы в GitHub CLI!", file=sys.stderr)
        print("Выполните: gh auth login", file=sys.stderr)
        return 1
    
    # Парсинг дат, если они указаны
    after_date = None
    before_date = None
    if args.after_date:
        try:
            after_date = parse_date(args.after_date)
            print(f"Фильтр по дате: репозитории, обновленные после {after_date.strftime('%Y-%m-%d')}", file=sys.stderr)
        except ValueError as e:
            print(f"Ошибка в формате даты (after-date): {e}", file=sys.stderr)
            return 1
    if args.before_date:
        try:
            before_date = parse_date(args.before_date)
            print(f"Фильтр по дате: репозитории, обновленные до {before_date.strftime('%Y-%m-%d')}", file=sys.stderr)
        except ValueError as e:
            print(f"Ошибка в формате даты (before-date): {e}", file=sys.stderr)
            return 1
    
    # Очистка кэша при необходимости
    if args.clear_cache:
        clear_cache(force=True)
        print("Кэш полностью очищен.", file=sys.stderr)
    
    # Получаем входные данные
    input_lines = []
    
    # Если указан файл ввода, читаем из него
    if args.input:
        try:
            with open(args.input, 'r') as f:
                input_lines = f.readlines()
            print(f"Прочитано {len(input_lines)} строк из файла {args.input}", file=sys.stderr)
        except FileNotFoundError:
            print(f"Ошибка: Файл {args.input} не найден", file=sys.stderr)
            return 1
    # Если указаны пользователи в аргументах командной строки
    elif args.users:
        input_lines = args.users
        print(f"Получено {len(input_lines)} пользователей из аргументов командной строки", file=sys.stderr)
    # Если нет ни файла, ни аргументов, проверяем stdin
    else:
        if not sys.stdin.isatty():  # Проверяем, есть ли данные в stdin
            input_lines = sys.stdin.readlines()
            print(f"Прочитано {len(input_lines)} строк из стандартного ввода", file=sys.stderr)
        else:
            parser.print_help()
            return 1
    
    # Обрабатываем входные данные
    process_input(input_lines, args.output, after_date, before_date)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
