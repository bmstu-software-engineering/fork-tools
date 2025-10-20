#!/bin/bash

# Проверка наличия gh cli
if ! command -v gh &> /dev/null; then
    echo "Ошибка: GitHub CLI (gh) не установлен!" >&2
    echo "Установите его с https://cli.github.com/" >&2
    exit 1
fi

# Проверка авторизации в gh
if ! gh auth status &> /dev/null; then
    echo "Ошибка: Вы не авторизованы в GitHub CLI!" >&2
    echo "Выполните: gh auth login" >&2
    exit 1
fi

# Массив для хранения всех репозиториев
declare -a all_repos=()

# Функция для извлечения username из различных форматов
extract_username() {
    local input="$1"
    
    # Удаляем пробелы
    input=$(echo "$input" | xargs)
    
    # Проверяем различные форматы
    if [[ "$input" =~ ^https?://github\.com/([^/]+)/?$ ]]; then
        # Формат: https://github.com/username
        echo "${BASH_REMATCH[1]}"
    elif [[ "$input" =~ ^github\.com/([^/]+)/?$ ]]; then
        # Формат: github.com/username
        echo "${BASH_REMATCH[1]}"
    elif [[ "$input" =~ ^@(.+)$ ]]; then
        # Формат: @username
        echo "${BASH_REMATCH[1]}"
    else
        # Предполагаем, что это просто username
        echo "$input"
    fi
}

# Читаем пользователей из stdin
while IFS= read -r input; do
    # Пропускаем пустые строки
    if [[ -z "$input" ]]; then
        continue
    fi
    
    # Извлекаем username
    username=$(extract_username "$input")
    
    if [[ -z "$username" ]]; then
        echo "Предупреждение: Не удалось извлечь имя пользователя из: '$input'" >&2
        continue
    fi
    
    echo "Получаем репозитории пользователя: $username (из входных данных: $input)" >&2
    
    # Создаём временный файл для захвата stderr
    temp_error=$(mktemp)
    
    # Получаем список репозиториев пользователя
    repos=$(gh repo list "$username" --limit 1000 --json nameWithOwner -q '.[].nameWithOwner' 2>"$temp_error")
    exit_code=$?
    
    if [[ $exit_code -eq 0 ]]; then
        # Проверяем, получили ли мы хоть что-то
        if [[ -z "$repos" ]]; then
            echo "  → У пользователя $username нет публичных репозиториев или они недоступны" >&2
        else
            repo_count=$(echo "$repos" | wc -l)
            echo "  → Найдено репозиториев: $repo_count" >&2
            
            # Добавляем репозитории в массив
            while IFS= read -r repo; do
                if [[ -n "$repo" ]]; then
                    all_repos+=("$repo")
                fi
            done <<< "$repos"
        fi
    else
        echo "Ошибка при получении репозиториев для $username:" >&2
        
        # Читаем содержимое ошибки
        error_message=$(cat "$temp_error")
        
        # Анализируем тип ошибки
        if [[ "$error_message" =~ "HTTP 404" ]] || [[ "$error_message" =~ "Could not resolve to a User" ]]; then
            echo "  → Пользователь '$username' не найден на GitHub" >&2
        elif [[ "$error_message" =~ "HTTP 403" ]]; then
            echo "  → Доступ запрещён (возможно превышен лимит запросов)" >&2
        elif [[ "$error_message" =~ "HTTP 401" ]]; then
            echo "  → Ошибка авторизации" >&2
        else
            echo "  → Детали ошибки: $error_message" >&2
        fi
    fi
    
    # Удаляем временный файл
    rm -f "$temp_error"
    
    echo "" >&2  # Пустая строка для читаемости
done

# Выводим все репозитории
printf '%s\n' "${all_repos[@]}"

# Выводим статистику в stderr
echo "========================================" >&2
echo "Всего найдено репозиториев: ${#all_repos[@]}" >&2
