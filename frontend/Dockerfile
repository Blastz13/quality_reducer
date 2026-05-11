# Используем официальный образ Nginx как базовый образ
FROM nginx

# Копируем статические HTML файлы в директорию /usr/share/nginx/html/
COPY index.html /usr/share/nginx/html/
COPY login.html /usr/share/nginx/html/
COPY registration.html /usr/share/nginx/html/
COPY history.html /usr/share/nginx/html/

# Копируем файл конфигурации Nginx с настройками
COPY nginx.conf /etc/nginx/nginx.conf

# Экспонируем порт 80, который используется по умолчанию Nginx
EXPOSE 80
