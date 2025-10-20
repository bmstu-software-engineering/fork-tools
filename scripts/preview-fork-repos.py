# #!/usr/bin/env python3
# # preview_forks.py

# import subprocess
# import json
# import sys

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
#     except subprocess.CalledProcessError:
#         return set()

# def _clean_repo_name(repo_name: str) -> str:
#     """
#     Очищает имя репозитория от лишних символов
#     """
#     return repo_name.strip().replace(')', '').split('#')[0].strip().split(' ')[0]

# def preview_forks(repos_file: str, org: str = "bmstu-software-engineering"):
#     """
#     Показывает предварительный просмотр того, какие форки будут созданы
#     """
#     with open(repos_file, 'r') as f:
#         repos = [_clean_repo_name(line.strip()) for line in f]

#     repos = [repo for repo in repos if len(repo) != 0]
#     # print(repos)

#     print(f"Организация: {org}")
#     print(f"Будет обработано {len(repos)} репозиториев:\n")
    
#     # Получаем существующие репозитории
#     print("Получение списка существующих репозиториев...")
#     existing_repos = get_existing_repos(org)
#     print(f"Найдено {len(existing_repos)} существующих репозиториев\n")
    
#     will_create = []
#     will_skip = []
#     errors = []
    
#     for i, repo_path in enumerate(repos, 1):
#         try:
#             cmd = ["gh", "repo", "view", repo_path, "--json", "name,description,owner"]
#             result = subprocess.run(cmd, capture_output=True, text=True, check=True)
#             repo_info = json.loads(result.stdout)
            
#             username = repo_info['owner']['login']
#             repo_name = repo_info['name']
#             description = repo_info.get('description', '')
            
#             new_name = f"fork-{username}-{repo_name}"
            
#             # Проверка длины имени
#             if len(new_name) > 100:
#                 max_repo_name_length = 100 - len(f"fork-{username}-")
#                 truncated_repo_name = repo_name[:max_repo_name_length]
#                 new_name = f"fork-{username}-{truncated_repo_name}"
            
#             new_description = f"[fork][{username}][unfiltered]: {description}" if description else f"[fork][{username}][unfiltered]"
            
#             status = "СУЩЕСТВУЕТ" if new_name in existing_repos else "СОЗДАТЬ"
#             symbol = "⏭️" if new_name in existing_repos else "✅"
            
#             print(f"{i}. {symbol} [{status}] {repo_path}")
#             print(f"   → {new_name}")
#             print(f"   → {new_description[:100]}{'...' if len(new_description) > 100 else ''}")
#             print()
            
#             if new_name in existing_repos:
#                 will_skip.append(repo_path)
#             else:
#                 will_create.append(repo_path)
            
#         except Exception as e:
#             print(f"{i}. ❌ [ОШИБКА] {repo_path}")
#             print(f"   → {e}\n")
#             errors.append(repo_path)
    
#     # Итоговая статистика
#     print(f"\n{'='*50}")
#     print(f"Статистика:")
#     print(f"✅ Будет создано: {len(will_create)}")
#     print(f"⏭️  Будет пропущено: {len(will_skip)}")
#     print(f"❌ Ошибки: {len(errors)}")
#     print(f"Всего: {len(repos)}")

# if __name__ == "__main__":
#     if len(sys.argv) < 2:
#         print("Использование: python preview_forks.py <файл_со_списком_репозиториев> [организация]")
#         sys.exit(1)
    
#     repos_file = sys.argv[1]
#     org = sys.argv[2] if len(sys.argv) > 2 else "bmstu-software-engineering"
    
#     preview_forks(repos_file, org)
