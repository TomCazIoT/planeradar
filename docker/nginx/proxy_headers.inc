# En-têtes transmis au backend Django.
proxy_http_version 1.1;
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
# Un seul X-Frame-Options (celui de Nginx) : Django envoie DENY, en double.
proxy_hide_header X-Frame-Options;
