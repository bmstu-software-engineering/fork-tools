# preview_forks.py

import argparse
import subprocess
import sys
from datetime import datetime
from gh_api_utils import get_existing_repos, clear_cache, get_repo_info

def _clean_repo_name(repo_name: str) -> str:
    """
    Очищает имя репозитория от лишних символов
    """
    return repo_name.strip().replace(')', '').split('#')[0].strip().split(' ')[0].replace('=', '')


def preview_forks(repos_file: str, org: str = "bmstu-software-engineering", clear_caches=False, output_file=None):
    """
    Показывает предварительный просмотр того, какие форки будут созданы
    """
    # Если указано очистить кэш
    if clear_caches:
        clear_cache(force=True)
        print("Кэш полностью очищен.")
    
    # Открываем выходной файл, если он указан
    out_file = None
    if output_file:
        out_file = open(output_file, 'w')
        
        # Записываем заголовок и информацию о команде
        cmd_line = f"python {' '.join(sys.argv)}"
        current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        print(f"# Предварительный просмотр форков", file=out_file)
        print(f"# Дата и время запуска: {current_time}", file=out_file)
        print(f"# Команда запуска: {cmd_line}", file=out_file)
        print(f"# Организация: {org}", file=out_file)
        print(f"# Файл со списком репозиториев: {repos_file}", file=out_file)
        print("", file=out_file)
    
    # Функция для вывода информации и в консоль, и в файл
    def log(message, end="\n"):
        print(message, end=end)
        if out_file:
            print(message, end=end, file=out_file)
            out_file.flush()  # Сбрасываем буфер для динамической записи
    
    with open(repos_file, 'r') as f:
        repos = list(filter(lambda x: len(x) != 0, [_clean_repo_name(line.strip()) for line in f if line.strip()]))

    
    log(f"Организация: {org}")
    log(f"Будет обработано {len(repos)} репозиториев:\n")
    
    # Получаем существующие репозитории
    log("Получение списка существующих репозиториев...")
    existing_repos = get_existing_repos(org, force=True)
    log(f"Найдено {len(existing_repos)} существующих репозиториев\n")
    
    will_create = []
    will_skip = []
    errors = []
    
    for i, repo_path in enumerate(repos, 1):
        try:
            log(f"{i}. Проверка репозитория: {repo_path}")
            
            repo_info = get_repo_info(repo_path)
            
            username = repo_info['owner']['login']
            repo_name = repo_info['name']
            description = repo_info.get('description', '')
            
            new_name = f"fork-{username}-{repo_name}"
            
            # Проверка длины имени
            if len(new_name) > 100:
                max_repo_name_length = 100 - len(f"fork-{username}-")
                truncated_repo_name = repo_name[:max_repo_name_length]
                new_name = f"fork-{username}-{truncated_repo_name}"
            
            new_description = f"[fork][{username}][unfiltered]: {description}" if description else f"[fork][{username}][unfiltered]"
            
            status = "СУЩЕСТВУЕТ" if new_name in existing_repos else "СОЗДАТЬ"
            symbol = "⏭️" if new_name in existing_repos else "✅"
            
            log(f"{i}. {symbol} [{status}] {repo_path}")
            log(f"   → {new_name}")
            log(f"   → {new_description[:100]}{'...' if len(new_description) > 100 else ''}")
            log("")
            
            if new_name in existing_repos:
                will_skip.append(repo_path)
            else:
                will_create.append(repo_path)
            
        except Exception as e:
            log(f"{i}. ❌ [ОШИБКА] {repo_path}")
            log(f"   → {e}\n")
            errors.append(repo_path)
    
    # Итоговая статистика
    log(f"\n{'='*50}")
    log(f"Статистика:")
    log(f"✅ Будет создано: {len(will_create)}")
    log(f"⏭️  Будет пропущено: {len(will_skip)}")
    log(f"❌ Ошибки: {len(errors)}")
    log(f"Всего: {len(repos)}")
    
    # Закрываем выходной файл, если он был открыт
    if out_file:
        out_file.close()
        print(f"Результаты сохранены в файл: {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Предварительный просмотр форков репозиториев')
    parser.add_argument('repos_file', help='Файл со списком репозиториев')
    parser.add_argument('--org', default="bmstu-software-engineering", help='Организация (по умолчанию: bmstu-software-engineering)')
    parser.add_argument('--clear-cache', action='store_true', help='Очистить кэш перед выполнением')
    parser.add_argument('--output', help='Файл для записи результатов')
    
    if len(sys.argv) < 2:
        parser.print_help()
        sys.exit(1)
    
    # Если первый аргумент не является опцией, считаем его именем файла
    if sys.argv[1].startswith('-'):
        args = parser.parse_args()
    else:
        # Ручной разбор для обратной совместимости
        repos_file = sys.argv[1]
        org = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else "bmstu-software-engineering"
        
        # Создаем псевдо-объект args
        class Args:
            pass
        
        args = Args()
        args.repos_file = repos_file
        args.org = org
        args.clear_cache = '--clear-cache' in sys.argv
        args.output = None
        
        # Проверяем, есть ли --output в аргументах
        if '--output' in sys.argv:
            output_index = sys.argv.index('--output')
            if output_index + 1 < len(sys.argv):
                args.output = sys.argv[output_index + 1]
    
    preview_forks(args.repos_file, args.org, args.clear_cache, args.output)
