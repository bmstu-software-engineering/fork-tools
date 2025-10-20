import subprocess
import json
import sys
import os
import hashlib
import time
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
    cmd_str = " ".join(command) if isinstance(command, list) else command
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

def get_github_data(command, timeout=10, force: bool = False):
    """Выполняет команду gh CLI и возвращает результат в виде JSON, с использованием кэша"""
    ensure_cache_dir()
    cache_file = get_cache_filename(command)
    
    # Проверяем кэш
    if is_cache_valid(cache_file) and not force:
        cached_data = get_from_cache(cache_file)
        if cached_data is not None:
            print(f"Используются кэшированные данные для: {' '.join(command) if isinstance(command, list) else command}")
            return cached_data
    
    # Если кэш недействителен или отсутствует, выполняем запрос
    try:
        print(f"Выполняется запрос к GitHub API: {' '.join(command) if isinstance(command, list) else command}")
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
        raise e
    except json.JSONDecodeError:
        print(f"Ошибка при декодировании JSON")
        raise ValueError("Ошибка декодирования JSON")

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

def list_org_forks(org):
    """
    Возвращает список fork-репозиториев в организации org (полные имена)
    """
    command = [
        "gh", "api", f"/orgs/{org}/repos", "--paginate", "--jq", ".[] | select(.fork == true) | .full_name"
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=True)
        # Каждый форк на отдельной строке
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]
    except subprocess.CalledProcessError as e:
        print(f"Ошибка при получении списка форков: {e.stderr}")
        return []

def sync_fork_with_upstream(fork_full_name):
    """
    Синхронизирует форк с upstream через gh repo sync
    """
    command = ["gh", "repo", "sync", fork_full_name]
    try:
        print(f"Выполняется команда: {' '.join(command)}")
        result = subprocess.run(command, text=True, check=True, stdout=sys.stdout, stderr=sys.stdout)
        return True, result.stdout
    except subprocess.CalledProcessError as e:
        return False, e.stderr

def is_upstream_history_linear(fork_full_name):
    """
    Проверяет, что история upstream линейная относительно форка (нет force-push/перетираний)
    Возвращает True если линейная, иначе False
    """
    import tempfile
    import shutil
    tmpdir = tempfile.mkdtemp()
    try:
        # Клонируем форк
        clone_cmd = ["git", "clone", "--bare", f"https://github.com/{fork_full_name}.git", tmpdir]
        print(f"Выполняется команда: {' '.join(clone_cmd)}")
        subprocess.run(clone_cmd, check=True, capture_output=True)
        
        # Получаем описание форка и родителя через gh api
        gh_api_cmd = ["gh", "api", f"/repos/{fork_full_name}"]
        print(f"Выполняется команда: {' '.join(gh_api_cmd)}")
        result = subprocess.run(gh_api_cmd, capture_output=True, text=True, check=True)
        repo_info = result.stdout
        import json
        try:
            repo_json = json.loads(repo_info)
            origin_branch = repo_json.get("default_branch")
            parent = repo_json.get("parent", {})
            upstream_full_name = parent.get("full_name")
            upstream_branch = parent.get("default_branch")
        except Exception as e:
            print(f"Ошибка при разборе JSON описания репозитория: {e}")
            return False
        if not origin_branch or not upstream_full_name or not upstream_branch:
            print(f"Не удалось получить имя главной ветки или upstream для {fork_full_name}")
            return False
        print(f"Главная ветка origin: {origin_branch}, upstream: {upstream_branch}")
        # Добавляем upstream remote
        remote_cmd = ["git", "--git-dir", tmpdir, "remote", "add", "upstream", f"https://github.com/{upstream_full_name}.git"]
        print(f"Выполняется команда: {' '.join(remote_cmd)}")
        subprocess.run(remote_cmd, check=True, capture_output=True)
        # Получаем все ветки upstream
        fetch_cmd = ["git", "--git-dir", tmpdir, "fetch", "upstream"]
        print(f"Выполняется команда: {' '.join(fetch_cmd)}")
        subprocess.run(fetch_cmd, check=True, capture_output=True)
        # Проверяем, что обе ветки существуют
        for remote, branch in [("origin", origin_branch), ("upstream", upstream_branch)]:
            rev_parse_cmd = ["git", "--git-dir", tmpdir, "rev-parse", f"{remote}/{branch}"]
            print(f"Выполняется команда: {' '.join(rev_parse_cmd)}")
            try:
                subprocess.run(rev_parse_cmd, check=True, capture_output=True)
            except subprocess.CalledProcessError:
                print(f"Ветка {branch} не найдена в {remote} для {fork_full_name}")
                return False
        # Сравниваем истории
        cmd = ["git", "--git-dir", tmpdir, "rev-list", "--left-right", "--count", f"upstream/{upstream_branch}...origin/{origin_branch}"]
        print(f"Выполняется команда: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        left_right = result.stdout.strip().split()
        if len(left_right) == 2:
            left, right = map(int, left_right)
            # Если в истории origin нет уникальных коммитов, а все upstream есть в origin — линейно
            return right == 0
        return False
    except Exception as e:
        print(f"Ошибка при проверке линейности истории: {e}")
        return False
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def get_existing_repos(org: str, force: bool = False) -> set:
    """
    Получает список всех существующих репозиториев в организации, используя кэширование
    """
    try:
        cmd = ["gh", "repo", "list", org, "--limit", "1000", "--json", "name",]
        repos_data = get_github_data(cmd, force=force)
        existing_repos = set()
        for repo in repos_data:
            existing_repos.add(repo['name'])
        return existing_repos
    except (subprocess.CalledProcessError, TimeoutError, ValueError) as e:
        print(f"Ошибка при получении списка репозиториев: {e}")
        return set()

def get_repo_info(repo_path: str, force: bool = False):
    """
    Получает информацию о репозитории, используя кэширование
    """
    cmd = ["gh", "repo", "view", repo_path, "--json", "name,description,owner"]
    return get_github_data(cmd, force=force)
