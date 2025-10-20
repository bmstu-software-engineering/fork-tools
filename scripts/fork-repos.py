#!/usr/bin/env python3

import subprocess
import sys
import time

from gh_api_utils import get_existing_repos, get_repo_info

# def get_repo_info(repo_path: str) -> Optional[Dict]:
#     """
#     Получает информацию о репозитории через gh cli
#     """
#     try:
#         cmd = ["gh", "repo", "view", repo_path, "--json", "name,description,owner"]
#         result = subprocess.run(cmd, capture_output=True, text=True, check=True)
#         return json.loads(result.stdout)
#     except subprocess.CalledProcessError as e:
#         print(f"Ошибка при получении информации о {repo_path}: {e}")
#         return None

def check_repo_exists(org: str, repo_name: str) -> bool:
    """
    Проверяет, существует ли репозиторий в организации
    """
    try:
        cmd = ["gh", "repo", "view", f"{org}/{repo_name}", "--json", "name"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
    except:
        return False

# def get_existing_repos(org: str) -> set:
#     """
#     Получает список всех существующих репозиториев в организации
#     """
#     try:
#         existing_repos = set()
#         cmd = ["gh", "repo", "list", org, "--limit", "1000", "--json", "name"]
#         result = subprocess.run(cmd, capture_output=True, text=True, check=True)
#         repos_data = json.loads(result.stdout)
#         for repo in repos_data:
#             existing_repos.add(repo['name'])
#         return existing_repos
#     except subprocess.CalledProcessError as e:
#         print(f"Предупреждение: не удалось получить список репозиториев организации: {e}")
#         return set()

def fork_repository(repo_path: str, new_name: str, new_description: str, org: str) -> bool:
    """
    Создает форк репозитория в указанную организацию
    """
    try:
        # Создаем форк
        cmd = ["gh", "repo", "fork", repo_path, "--org", org, "--clone=false", f'--fork-name={new_name}']
        subprocess.run(cmd, check=True)
        
        # # Ждем немного, чтобы форк создался
        # time.sleep(2)
        
        # # Переименовываем форк
        # old_name = repo_path.split('/')[-1]
        # rename_cmd = ["gh", "repo", "rename", new_name, "-R", f"{org}/{old_name}", "--yes"]
        # subprocess.run(rename_cmd, check=True)
        
        # # Обновляем описание
        # if new_description:
        #     desc_cmd = ["gh", "repo", "edit", f"{org}/{new_name}", 
        #                "--description", new_description]
        #     subprocess.run(desc_cmd, check=True)
        
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"Ошибка при создании форка {repo_path}: {e}")
        return False

def _clean_repo_name(repo_name: str) -> str:
    """
    Очищает имя репозитория от лишних символов
    """
    return repo_name.strip().replace(')', '').split('#')[0].strip().split(' ')[0].replace('=', '')

def process_repositories(repos_file: str, org: str = "bmstu-software-engineering"):
    """
    Обрабатывает список репозиториев из файла
    """
    with open(repos_file, 'r') as f:
        repos = list(filter(lambda x: len(x) != 0, [_clean_repo_name(line.strip()) for line in f if line.strip()]))
    
    success_count = 0
    skip_count = 0
    error_count = 0
    
    # Получаем список существующих репозиториев для более быстрой проверки
    print("Получение списка существующих репозиториев в организации...")
    existing_repos = get_existing_repos(org, force=True)
    print(f"Найдено {len(existing_repos)} существующих репозиториев\n")
    
    for i, repo_path in enumerate(repos, 1):
        print(f"\n[{i}/{len(repos)}] Обработка {repo_path}...")
        
        # Получаем информацию о репозитории
        repo_info = get_repo_info(repo_path)
        if not repo_info:
            error_count += 1
            continue
        
        # Извлекаем данные
        username = repo_info['owner']['login']
        repo_name = repo_info['name']
        description = repo_info.get('description', '')
        
        # Формируем новое имя и описание
        new_name = f"fork-{username}-{repo_name}"
        new_description = f"[fork][{username}][unfiltered]: {description}" if description else f"[fork][{username}][unfiltered]"
        
        # Проверяем длину имени репозитория (GitHub ограничение - 100 символов)
        if len(new_name) > 100:
            print(f"  ⚠️  Имя репозитория слишком длинное ({len(new_name)} символов), обрезаем...")
            # Обрезаем имя репозитория, оставляя место для fork- и username
            max_repo_name_length = 100 - len(f"fork-{username}-")
            truncated_repo_name = repo_name[:max_repo_name_length]
            new_name = f"fork-{username}-{truncated_repo_name}"
            print(f"  📝 Новое имя: {new_name}")
        
        # Быстрая проверка по кешированному списку
        if new_name in existing_repos:
            print(f"  ⏭️  Форк {new_name} уже существует, пропускаем")
            skip_count += 1
            continue
        
        # Двойная проверка через API (на случай если кеш устарел)
        if check_repo_exists(org, new_name):
            print(f"  ⏭️  Форк {new_name} уже существует (проверка API), пропускаем")
            existing_repos.add(new_name)  # Обновляем кеш
            skip_count += 1
            continue
        
        # Проверяем, не является ли исходный репозиторий уже форком из нашей организации
        if repo_path.startswith(f"{org}/"):
            print(f"  ⏭️  Репозиторий уже находится в организации {org}, пропускаем")
            skip_count += 1
            continue
        
        # Создаем форк
        print(f"  🍴 Создание форка: {new_name}")
        print(f"  📝 Описание: {new_description[:80]}...")
        
        if fork_repository(repo_path, new_name, new_description, org):
            print(f"  ✅ Успешно создан форк!")
            success_count += 1
            existing_repos.add(new_name)  # Добавляем в кеш
        else:
            print(f"  ❌ Ошибка при создании форка")
            error_count += 1
        
        # Небольшая задержка между запросами
        time.sleep(1)
    
    # Итоговая статистика
    print(f"\n{'='*50}")
    print(f"Обработка завершена!")
    print(f"✅ Успешно создано: {success_count}")
    print(f"⏭️  Пропущено (уже существуют): {skip_count}")
    print(f"❌ Ошибки: {error_count}")
    print(f"Всего обработано: {len(repos)}")

def main():
    if len(sys.argv) < 2:
        print("Использование: python fork_repos.py <файл_со_списком_репозиториев> [организация]")
        print("Пример: python fork_repos.py repos.txt bmstu-software-engineering")
        sys.exit(1)
    
    repos_file = sys.argv[1]
    org = sys.argv[2] if len(sys.argv) > 2 else "bmstu-software-engineering"
    
    # Проверяем, что gh установлен и авторизован
    try:
        subprocess.run(["gh", "auth", "status"], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        print("Ошибка: GitHub CLI не установлен или не авторизован")
        print("Установите gh и выполните: gh auth login")
        sys.exit(1)
    
    # Проверяем доступ к организации
    try:
        subprocess.run(["gh", "repo", "list", org, "--limit", "1"], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        print(f"Ошибка: Нет доступа к организации {org}")
        sys.exit(1)
    
    print(f"Начинаем создание форков в организацию: {org}")
    process_repositories(repos_file, org)

if __name__ == "__main__":
    main()
