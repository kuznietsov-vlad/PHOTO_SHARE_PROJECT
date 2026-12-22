# Деплой

Потрібна одна віртуальна машина в будь-якій хмарі. На ній у Docker працюють PostgreSQL, API і Caddy, який сам отримує сертифікат HTTPS. Порт бази назовні не відкритий.

## 1. Машина

- Ubuntu 24.04, від 2 ГБ пам'яті і 20 ГБ диска
- статична публічна IP-адреса
- у налаштуваннях мережі відкриті порти 22, 80 і 443

## 2. Перший запуск

На машині:

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

Вийти і зайти по SSH ще раз, потім:

```bash
git clone https://github.com/kuznietsov-vlad/PHOTO_SHARE_PROJECT.git ~/photoshare
cd ~/photoshare
cp .env.prod.example .env
chmod 600 .env
nano .env
docker compose -f docker-compose.prod.yml up --build -d
```

Домен купувати не обов'язково. Якщо IP `203.0.113.5`, у `DOMAIN` можна написати `203-0-113-5.sslip.io`, ця адреса веде на той самий IP.

Перевірка:

```bash
curl https://203-0-113-5.sslip.io/api/healthchecker
```

Swagger відкривається за адресою `/docs`.

**Одразу після запуску треба зареєструватися.** Перший користувач стає адміністратором, тож інакше ним може стати хтось чужий.

## 3. Автоматичний деплой

Після кожного merge в `main` GitHub проганяє тести і, якщо вони пройшли, оновлює сервер.

На машині створити окремий ключ:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/github_deploy
cat ~/.ssh/github_deploy.pub >> ~/.ssh/authorized_keys
cat ~/.ssh/github_deploy
```

На GitHub, Settings → Secrets and variables → Actions, додати secrets:

| Назва | Значення |
|---|---|
| `SSH_HOST` | IP машини |
| `SSH_USER` | користувач на машині |
| `SSH_KEY` | приватний ключ, який вивела остання команда |
| `SSH_KNOWN_HOSTS` | вивід `ssh-keyscan -t ed25519 <IP>` зі свого комп'ютера |

І у вкладці Variables змінну `DEPLOY_ENABLED` зі значенням `true`. Без неї деплой пропускається. Після цього файл ключа на машині видалити: `rm ~/.ssh/github_deploy`.

Оновити вручну можна так: `~/photoshare/scripts/deploy.sh`.

## 4. Копії бази

Щоденна копія о 3:00, зберігається 7 днів. Додати через `crontab -e`:

```
0 3 * * * $HOME/photoshare/scripts/backup.sh
```

Відновлення:

```bash
cd ~/photoshare
docker compose -f docker-compose.prod.yml exec -T db pg_restore -U photoshare -d photoshare --clean --if-exists < ~/backups/ФАЙЛ.dump
```

Копії лежать на тій самій машині, тому час від часу їх варто завантажувати до себе.

## Якщо щось не працює

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs api caddy
```

Найчастіша причина помилки з HTTPS: закриті порти 80 і 443 або неправильний `DOMAIN`.
