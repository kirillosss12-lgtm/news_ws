import json
from aiohttp import web, WSMsgType

# Хранилище активных WebSocket-подключений и истории новостей
connected_clients = set()
news_history = []


async def index(request):
    """Отдаём HTML-страницу клиента."""
    return web.FileResponse('./index.html')


async def ping_handler(request):
    """Пункт 3: безопасный GET-запрос для проверки соединения (ничего не меняет)."""
    return web.json_response({'status': 'ok', 'clients': len(connected_clients)})


async def websocket_handler(request):
    """Пункт 1 и 3: WebSocket-подключение с автоматическим ping/pong (heartbeat)."""
    ws = web.WebSocketResponse(heartbeat=15.0)
    await ws.prepare(request)

    connected_clients.add(ws)
    print(f'Клиент подключился. Всего клиентов: {len(connected_clients)}')

    # При подключении отправляем клиенту уже существующие новости
    for item in news_history:
        await ws.send_json(item)

    try:
        async for msg in ws:
            if msg.type == WSMsgType.TEXT:
                # Ответ на клиентский ping-запрос проверки связи
                if msg.data == 'ping':
                    await ws.send_str('pong')
            elif msg.type == WSMsgType.ERROR:
                print(f'Ошибка WebSocket: {ws.exception()}')
    finally:
        connected_clients.discard(ws)
        print(f'Клиент отключился. Всего клиентов: {len(connected_clients)}')

    return ws


async def post_news_handler(request):
    """Пункт 2: приём новости методом POST /news и рассылка всем клиентам."""
    try:
        if request.content_type == 'application/json':
            data = await request.json()
        else:
            data = await request.post()
    except Exception:
        return web.json_response({'error': 'Некорректный формат данных'}, status=400)

    title = str(data.get('title', '')).strip()
    text = str(data.get('text', '')).strip()

    if not title or not text:
        return web.json_response(
            {'error': 'Поля "title" и "text" обязательны'}, status=400
        )

    news_item = {'title': title, 'text': text}
    news_history.append(news_item)

    # Рассылаем новость всем подключённым WebSocket-клиентам
    dead_clients = set()
    for ws in connected_clients:
        try:
            await ws.send_json(news_item)
        except Exception:
            dead_clients.add(ws)

    connected_clients.difference_update(dead_clients)

    return web.json_response(
        {'status': 'sent', 'delivered_to': len(connected_clients), 'news': news_item},
        status=201,
    )


app = web.Application()
app.router.add_get('/', index)
app.router.add_get('/ping', ping_handler)
app.router.add_get('/ws', websocket_handler)
app.router.add_post('/news', post_news_handler)

if __name__ == '__main__':
    web.run_app(app, host='127.0.0.1', port=8080)
