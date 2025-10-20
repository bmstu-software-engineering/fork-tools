#!/usr/bin/env python3
import sys
from gh_api_utils import list_org_forks, is_upstream_history_linear, sync_fork_with_upstream

def main():
    if len(sys.argv) != 2:
        print(f"Usage: python3 {sys.argv[0]} <org>")
        sys.exit(1)
    org = sys.argv[1]
    forks = list_org_forks(org)
    print(f"Найдено {len(forks)} форков в организации {org}")
    success = 0
    failed = 0
    for fork in forks:
        print(f"Проверка форка: {fork}")
        # if is_upstream_history_linear(fork):
        #     print(f"  История линейная. Синхронизирую...")
        ok, msg = sync_fork_with_upstream(fork)
        if ok:
            # print(f"  Успешно синхронизирован.")
            success += 1
        else:
            print(f"  Ошибка при синхронизации: {msg}")
            failed += 1
        # else:
        #     print(f"  ВНИМАНИЕ: История upstream не линейная! Форк не обновлён.")
        #     failed += 1
    print("====================")
    print(f"Успешно синхронизировано: {success}")
    print(f"Не обновлено (ошибка/нелинейная история): {failed}")

if __name__ == "__main__":
    main() 