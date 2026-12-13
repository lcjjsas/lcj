#!/usr/bin/env bash
# 头屯河遥测平台 一键部署（Ubuntu 22.04 / Debian 12）
# 用法：sudo bash deploy.sh
set -e

APP_DIR=/opt/hydro
REPO=https://github.com/lcjjsas/lcj.git
SECRETS="$APP_DIR/platform/secrets.env"

echo "==> 1/6 安装 Docker、Git、Python"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://mirrors.cloud.tencent.com/docker-ce/linux/ubuntu/gpg \
    | gpg --dearmor -o /usr/share/keyrings/docker.gpg
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker.gpg] \
https://mirrors.cloud.tencent.com/docker-ce/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-compose-plugin git python3-pip >/dev/null
else
  apt-get install -y -qq docker-compose-plugin git python3-pip >/dev/null
fi

echo "==> 2/6 拉取代码"
mkdir -p /opt
if [ -d "$APP_DIR/.git" ]; then
  cd "$APP_DIR" && git pull --quiet
elif [ -d "$APP_DIR/platform" ]; then
  echo "    已有代码目录，跳过拉取"
else
  git clone --quiet "$REPO" "$APP_DIR"
fi
cd "$APP_DIR/platform"

echo "==> 3/6 配置密钥（只写本机，不进仓库）"
if [ ! -f "$SECRETS" ]; then
  if [ -z "${QWKEY:-}" ] || [ -z "${QWHOST:-}" ]; then
    read -rp "  和风天气 Key: " QWKEY
    read -rp "  和风天气 Host: " QWHOST
    read -rp "  雨量账号密码: " RAINPW
    read -rp "  径流账号密码: " RUNOFFPW
  else
    RAINPW="${RAIN_MQTT_PWD:-}"
    RUNOFFPW="${RUNOFF_MQTT_PWD:-}"
  fi
  cat > "$SECRETS" <<EOF
QWKEY=$QWKEY
QWHOST=$QWHOST
RAIN_MQTT_PWD=$RAINPW
RUNOFF_MQTT_PWD=$RUNOFFPW
EOF
  chmod 600 "$SECRETS"
fi
set -a; . "$SECRETS"; set +a
printf '%s' "$QWKEY"  > qweather.key
printf '%s' "$QWHOST" > qweather.host
chmod 600 qweather.key qweather.host

echo "==> 4/6 启动 PostgreSQL 与 Mosquitto"
docker compose up -d
for i in $(seq 1 30); do
  docker exec hydro-pg pg_isready -U hydro >/dev/null 2>&1 && break
  sleep 2
done

echo "==> 5/6 写入 120 个测站并安装依赖"
docker exec -i hydro-pg psql -U hydro -d hydro < db/seed_stations.sql >/dev/null
pip3 install --quiet -i https://pypi.tuna.tsinghua.edu.cn/simple \
  flask psycopg2-binary paho-mqtt pyproj gunicorn

echo "==> 6/6 注册为系统服务"
cat > /etc/systemd/system/hydro-collector.service <<EOF
[Unit]
Description=Hydro MQTT Collector
After=network.target docker.service

[Service]
Type=simple
WorkingDirectory=$APP_DIR/platform
EnvironmentFile=$SECRETS
ExecStart=/usr/bin/python3 collector_provider.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/hydro-web.service <<EOF
[Unit]
Description=Hydro Web Platform
After=network.target docker.service

[Service]
Type=simple
WorkingDirectory=$APP_DIR/platform
ExecStart=/usr/bin/python3 app.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now hydro-collector hydro-web

IP=$(curl -s --max-time 5 ifconfig.me || hostname -I | awk '{print $1}')
echo
echo "============================================"
echo " 部署完成"
echo " 网站：http://$IP:8000    账号 admin / admin123"
echo " 别忘了在腾讯云控制台安全组放行 8000 端口"
echo " 日志：journalctl -u hydro-web -f"
echo "============================================"
