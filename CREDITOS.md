# Créditos y declaración de recursos

Proyecto 5 — Rompecabezas deslizante: ordenar piezas numeradas
Asignatura: Arquitectura de Computadoras · Universidad Tecnológica de Honduras · Diciembre de 2026

## 1. Declaración del grupo

1. El código fuente entregado (modelos, vistas, servicios, motor del juego, plantillas, hojas de estilo y scripts) es obra del grupo integrado por Dolores Gabriela Hernandez Argueta, Joel Alexander Banegas, Joseph Ahudizalan Galdamez Alvarez, Junior Alexander Ortiz, Junior Geovany Rosales Perez, Lester Gerardo Aguirre Machado, Victor Bernardo Dubon y Victor Manuel Estrada Del CID. No se copió código de otros grupos ni de repositorios públicos. El motor resoluble, las pruebas automatizadas y la organización en capas se tomaron como base técnica del trabajo previo del integrante Alexander y se adaptaron a la ficha del Proyecto 5; la paleta sobria, la tipografía del sistema y el diseño de audio se tomaron como referencia estética y sonora del trabajo previo del integrante Joel Alexander Banegas, también adaptados por el grupo.
2. **Todo el audio del juego se genera en el navegador con Web Audio API.** Los efectos (deslizamiento, movimiento inválido, pieza bien colocada, alerta de tiempo, victoria y derrota) y la música de fondo en bucle se producen con osciladores, envolventes de ganancia y temporización del `AudioContext`, definidos en el código JavaScript del proyecto. **No se emplean archivos de audio externos** (`.mp3`, `.wav`, `.ogg` ni formatos similares), muestras grabadas, servicios de streaming ni bibliotecas de sonido de terceros.
3. No se usaron recursos de terceros en el producto entregado: no hay imágenes, ilustraciones, fuentes tipográficas descargadas, plantillas visuales ni motores de juego externos. La tipografía es la pila del sistema operativo (`system-ui`, `-apple-system`, `Segoe UI`, `Roboto`, `sans-serif`) y los colores y componentes se definieron en CSS propio.
4. El logotipo institucional de la Universidad Tecnológica de Honduras que aparece en la portada del informe técnico y de la presentación se reproduce desde el documento oficial de la asignatura únicamente para identificar a la universidad. No es un recurso sonoro, visual decorativo ni de código del juego.
5. El grupo declaró el uso de asistentes de inteligencia artificial en `BITACORA_IA.md`, con las consultas, decisiones y verificaciones correspondientes. Todo el código entregado fue comprendido y puede ser explicado por sus integrantes.

## 2. Herramientas y licencias

Las siguientes herramientas son software de desarrollo, ejecución e infraestructura; no son recursos incorporados al producto del juego. Se citan con su licencia pública correspondiente.

| Herramienta | Uso en el proyecto | Licencia | Sitio oficial |
| --- | --- | --- | --- |
| Python 3.12 | Lenguaje y entorno de ejecución del backend | Python Software Foundation License (PSF), de tipo BSD | https://www.python.org/ |
| Django 5.2 LTS | Framework web: modelos, autenticación, vistas, endpoints JSON y pruebas | BSD 3-Clause License | https://www.djangoproject.com/ |
| PostgreSQL 16 | Base de datos de usuarios, partidas, movimientos y catálogos | PostgreSQL License, de tipo BSD | https://www.postgresql.org/ |
| Docker Engine 29.10.1 | Construcción y ejecución de imágenes y contenedores | Apache License 2.0 | https://www.docker.com/ |
| Docker Compose v5.8.1 | Orquestación de los servicios proxy, web y db | Apache License 2.0 | https://docs.docker.com/compose/ |
| nginx 1.27-alpine | Proxy inverso interno del proyecto de Compose, reenvío y archivos estáticos | BSD 2-Clause License | https://nginx.org/ |
| Caddy 2.11.9 | Proxy inverso en el host, terminación TLS y certificados Let's Encrypt | Apache License 2.0 | https://caddyserver.com/ |
| Gunicorn | Servidor WSGI de producción que ejecuta la aplicación Django | BSD 3-Clause License | https://gunicorn.org/ |
| Let's Encrypt | Autoridad de certificación para el certificado HTTPS | Servicio público; certificados emitidos bajo condiciones de uso abiertas | https://letsencrypt.org/ |

## 3. Nota sobre el despliegue

La infraestructura de producción corresponde a una máquina virtual de Azure for Students con Ubuntu Server 24.04.5 LTS, usuario no root `azureuser`, acceso SSH por llave y Docker Engine con Compose instalados desde los repositorios oficiales. Los secretos se mantienen en un archivo `.env` fuera del repositorio; en el repositorio solo se entrega `.env.example`.
