
```shell
python3 scripts/recursive-search-users.py --depth 50 --max-connections 500 $GITHUB_USER
```

```shell
python3 scripts/list_of_repos.py -i '~/data/recursive-search-2025-08-18-50-500.txt' --after-date 2024-09-01
```

```shell
python3 scripts/preview_forks_repos_v2.py ~/data/recursive-search-2025-08-18-50-500-repos.txt
```

```shell
python3 scripts/fork-repos.py ~/data/recursive-search-2025-08-18-50-500-repos.txt            
```

```shell
# sync
```

last run flow:
```
python3 scripts/recursive-search-users.py --depth 50 --max-connections 500 $GITHUB_USER 
python3 scripts/list_of_repos.py -i ~/data/recursive-search-2025-08-18-50-500.txt --after-date 2024-09-01
python3 scripts/preview_forks_repos_v2.py ~/data/recursive-search-2025-08-18-50-500-repos.txt
: 1755511307:0;python3 scripts/fork-repos.py ~/data/recursive-search-2025-08-18-50-500-repos.txt
```
