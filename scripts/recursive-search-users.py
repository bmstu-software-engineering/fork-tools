#!/usr/bin/env python3
import re
import subprocess
import json
import argparse
import os
from collections import deque
import hashlib
import time
import sys
from datetime import datetime

# Папка для кэша
CACHE_DIR = os.path.join(os.path.dirname(__file__), ".github_api_cache")
# TTL кэша в секундах (5 дней)
CACHE_TTL = 5 * 24 * 60 * 60

def ensure_cache_dir():
    """Убеждается, что директория для кэша существует"""
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR)

def get_cache_filename(command):
    """Создает уникальное имя файла для кэша на основе команды"""
    # Создаем хеш от строкового представления команды
    cmd_str = " ".join(command)
    hash_obj = hashlib.md5(cmd_str.encode())
    return os.path.join(CACHE_DIR, f"{hash_obj.hexdigest()}.json")

def is_cache_valid(cache_file):
    """Проверяет, действителен ли кэш"""
    if not os.path.exists(cache_file):
        return False
    
    # Проверяем время модификации файла
    file_mtime = os.path.getmtime(cache_file)
    cache_age = time.time() - file_mtime
    
    return cache_age < CACHE_TTL

def get_from_cache(cache_file):
    """Получает данные из кэша"""
    try:
        with open(cache_file, 'r') as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return None

def save_to_cache(cache_file, data):
    """Сохраняет данные в кэш"""
    with open(cache_file, 'w') as f:
        json.dump(data, f)

def get_github_data(command, timeout=2):
    """Выполняет команду gh CLI и возвращает результат в виде JSON, с использованием кэша"""
    ensure_cache_dir()
    cache_file = get_cache_filename(command)
    
    # Проверяем кэш
    if is_cache_valid(cache_file):
        cached_data = get_from_cache(cache_file)
        if cached_data is not None:
            print(f"Используются кэшированные данные для: {' '.join(command)}")
            return cached_data
    
    # Если кэш недействителен или отсутствует, выполняем запрос
    try:
        print(f"Выполняется запрос к GitHub API: {' '.join(command)}")
        result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=timeout)
        data = json.loads(result.stdout)
        
        # Сохраняем результат в кэш
        save_to_cache(cache_file, data)
        return data
    except subprocess.TimeoutExpired:
        print(f"Таймаут при выполнении команды: {command}")
        raise TimeoutError(f"Таймаут при выполнении команды: {command}")
    except subprocess.CalledProcessError as e:
        print(f"Ошибка при выполнении команды: {e}")
        print(f"Stderr: {e.stderr}")
        return []
    except json.JSONDecodeError:
        print(f"Ошибка при декодировании JSON")
        return []

def get_followers(username):
    """Получает список подписчиков пользователя"""
    command = ["gh", "api", f"/users/{username}/followers", "--paginate"]
    followers = get_github_data(command, timeout=2)
    return [user["login"] for user in followers]

def get_following(username):
    """Получает список тех, на кого подписан пользователь"""
    command = ["gh", "api", f"/users/{username}/following", "--paginate"]
    following = get_github_data(command, timeout=2)
    return [user["login"] for user in following]

def iu7_repository_name(repo_name) -> bool:
    """Проверяет, есть ли у пользователя репозиторий с 'iu7' в названии"""
    pattern = re.compile(r'(iu7|ics7|cs7|bmstu)', re.IGNORECASE)
    return pattern.search(repo_name) is not None

def has_iu7_repository(username):
    """Проверяет, есть ли у пользователя репозиторий с 'iu7' в названии"""
    command = ["gh", "api", f"/users/{username}/repos", "--paginate"]
    try:
        repos = get_github_data(command, timeout=2)
    except TimeoutError:
        print(f"Таймаут при получении репозиториев для {username}, пропускаем пользователя")
        return False

    
    # pattern = re.compile(r'(iu7|ics7|bmstu)', re.IGNORECASE)
    for repo in repos:
        # if pattern.search(repo["name"]):
        if iu7_repository_name(repo["name"]):
            print(f"Пользователь {username} имеет репозиторий с 'iu7' в названии: {repo['name']}")
            return True

    print(f"Пользователь {username} не имеет репозиторий с 'iu7' в названии")
    return False

def recursive_search(start_username, max_depth, max_connections, output_file):
    """
    Рекурсивно ищет связанные аккаунты GitHub
    
    Args:
        start_username: Начальное имя пользователя
        max_depth: Максимальная глубина рекурсии
        max_connections: Максимальное количество связей, при котором запускается рекурсия
        output_file: Файл для динамической записи результатов
    
    Returns:
        Множество найденных уникальных имен пользователей
    """
    visited = set()  # Множество посещенных пользователей
    queue = deque([(start_username, 0)])  # Очередь (имя пользователя, глубина)
    
    # Открываем файл для динамической записи результатов
    with open(output_file, 'w') as f:
        # Записываем заголовок и информацию о команде
        cmd_line = f"python {' '.join(sys.argv)}"
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        f.write(f"# Рекурсивный поиск связанных аккаунтов GitHub\n")
        f.write(f"# Дата и время запуска: {current_time}\n")
        f.write(f"# Команда запуска: {cmd_line}\n")
        f.write(f"# Начальный пользователь: {start_username}\n")
        f.write(f"# Максимальная глубина: {max_depth}\n")
        f.write(f"# Максимум связей: {max_connections}\n\n")
        f.write("# Найденные пользователи (обновляется динамически):\n")
        
        # Записываем начального пользователя
        f.write(f"{start_username} (начальный)\n")
        f.flush()  # Сбрасываем буфер, чтобы обновления были видны немедленно
    
    while queue:
        print("Текущая длинна очереди: ", len(queue))

        username, depth = queue.popleft()
        
        if username in visited:
            continue

        visited.add(username)
        print(f"Обработка пользователя: {username} (глубина: {depth})")
        
        # Если это не начальный пользователь, записываем его в файл
        if username != start_username:
            with open(output_file, 'a') as f:
                f.write(f"{username} (глубина: {depth})\n")
                f.flush()  # Сбрасываем буфер
        
        # Если достигнута максимальная глубина, прекращаем углубляться
        if depth >= max_depth:
            continue
        
        # Получаем подписчиков и подписки с таймером в 2 секунды
        try:
            followers = get_followers(username)
        except TimeoutError:
            print(f"Таймаут при получении подписчиков для {username}, пропускаем пользователя")
            continue
            
        try:
            following = get_following(username)
        except TimeoutError:
            print(f"Таймаут при получении подписок для {username}, пропускаем пользователя")
            continue
        
        # Если у пользователя слишком много связей, пропускаем рекурсию для него
        if username == start_username: # Если это начальный пользователь, то пропускаем проверку на слишком много связей
            pass
        elif len(followers) > max_connections or len(following) > max_connections:
            print(f"Пропуск рекурсивного поиска для {username}: слишком много связей ({len(followers)} подписчиков, {len(following)} подписок)")
            continue
        
        # Добавляем в очередь новых пользователей
        for user in followers + following:
            if user not in visited:
                if has_iu7_repository(user):
                    queue.append((user, depth + 1))

                # queue.append((user, depth + 1))
    
    # Дополняем файл статистикой после завершения поиска
    with open(output_file, 'a') as f:
        end_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        f.write(f"\n# Поиск завершен в: {end_time}\n")
        f.write(f"# Всего найдено: {len(visited)} пользователей\n")
    
    return visited

def clear_cache(force=False):
    """Очищает устаревшие файлы кэша или все файлы, если force=True"""
    if not os.path.exists(CACHE_DIR):
        return
    
    now = time.time()
    count = 0
    
    for filename in os.listdir(CACHE_DIR):
        file_path = os.path.join(CACHE_DIR, filename)
        if os.path.isfile(file_path):
            if force or (now - os.path.getmtime(file_path) > CACHE_TTL):
                os.remove(file_path)
                count += 1
    
    if count > 0:
        print(f"Удалено {count} файлов кэша.")


def main():
    parser = argparse.ArgumentParser(description='Рекурсивный поиск связанных аккаунтов GitHub')
    parser.add_argument('username', help='Имя пользователя GitHub для начала поиска')
    parser.add_argument('--depth', type=int, default=2, help='Максимальная глубина рекурсии (по умолчанию: 2)')
    parser.add_argument('--max-connections', type=int, default=100, 
                        help='Максимальное количество связей для запуска рекурсии (по умолчанию: 100)')
    parser.add_argument('--output', default=None, 
                        help='Имя выходного файла (по умолчанию: ./data/recursive-search-{today-date}-{depth}-{max-connections}.txt)')
    parser.add_argument('--clear-cache', action='store_true',
                        help='Очистить кэш перед выполнением')

    args = parser.parse_args()
    
    # Создаем имя файла по умолчанию, если не указано
    if args.output is None:
        today_date = datetime.now().strftime('%Y-%m-%d')
        default_filename = f"recursive-search-{today_date}-{args.depth}-{args.max_connections}.txt"
        args.output = os.path.join("data", default_filename)
    
    # Создаем директорию data, если она не существует
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    if args.clear_cache:
        clear_cache(force=True)
        print("Кэш полностью очищен.")
    else:
        # Просто очищаем устаревшие файлы
        clear_cache()
    
    # Проверка авторизации в gh CLI
    try:
        subprocess.run(["gh", "auth", "status"], capture_output=True, check=True)
    except subprocess.CalledProcessError:
        print("Ошибка: Вы не авторизованы в GitHub CLI. Выполните 'gh auth login' перед запуском скрипта.")
        return
    
    print(f"Начало поиска от пользователя: {args.username}")
    print(f"Максимальная глубина: {args.depth}")
    print(f"Максимум связей: {args.max_connections}")
    print(f"Результаты будут записаны в файл: {args.output}")
    
    # Запуск рекурсивного поиска с передачей имени файла для динамической записи
    users = recursive_search(args.username, args.depth, args.max_connections, args.output)
    
    # Дополнительно создаем отсортированный файл с результатами
    output_dir = os.path.dirname(args.output)
    output_filename = os.path.basename(args.output)
    sorted_filename = f"sorted_{output_filename}"
    sorted_file = os.path.join(output_dir, sorted_filename) if output_dir else sorted_filename
    with open(sorted_file, 'w') as f:
        f.write(f"# Отсортированный список пользователей GitHub, связанных с {args.username}\n")
        f.write(f"# Всего найдено: {len(users)} пользователей\n\n")
        for user in sorted(users):
            f.write(f"{user}\n")
    
    print(f"Поиск завершен. Найдено {len(users)} пользователей.")
    print(f"Динамические результаты сохранены в файл: {args.output}")
    print(f"Отсортированный список сохранен в файл: {sorted_file}")

if __name__ == "__main__":
    main()
