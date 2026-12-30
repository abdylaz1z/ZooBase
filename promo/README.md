# Проморолик ZooBase

15 секунд, 960 × 540, 24 кадра/с. В ролике показаны экраны приложения из материалов проекта. Камера меняет ракурс, приближается и ускоряется на переходах. Звуковая дорожка синтезирована при рендере.

Готовый файл — [ZooBase-promo.mp4](ZooBase-promo.mp4).

## Повторный рендер

Нужны Python 3, Pillow, NumPy и FFmpeg с libx264 и AAC.

```bash
python3 -m pip install Pillow numpy
OPENBLAS_NUM_THREADS=1 python3 promo/render.py
```

Запускайте команду из корня репозитория. Рендер создаёт MP4 и промежуточные файлы в `promo/`. Шрифты берутся из `zoobase/assets/fonts/`.
