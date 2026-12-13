import asyncio, json, os
from pathlib import  Path
from aiogram import Bot, Dispatcher,F
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup as KB, InlineKeyboardButton as Btn
from aiogram.utils.chat_member import ADMINS

TOKEN = os.getenv('')
ADMIN = int(os.getenv(''))
CODE = os.getenv('')
INTERVAL = 30
D = Path(__file__).parent
SUB_F, SRV_F = D / 'subs.json', D / 'servers.txt'

bot, dp = Bot(TOKEN), Dispatcher()
subs = set(json.loads(SUB_F.read_text())) if SUB_F.exists() else set()
state = {}
def save(): SUB_F.write_text(json.dumps(list(subs)))
def servers(): return [s.strip() for s in SRV_F.read_text().splitlines() if s.strip() and not s.startswith('#')]

async def alive(h):
    if ":" in h:
        host, port = h.rsplit(':', 1)
        try:
            _, w = await asyncio.wait_for(asyncio.open_connection(host, int(port)), 3)
            w.close(); return True
        except Exception: return False
    p = await asyncio.create_subprocess_exec('ping', '-c', '1', '-W', '2', h,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    return await p.wait() == 0

async def notify(text):
    for u in subs:
        try: await  bot.send_message(u, text)\
        except Exception: pass

    async def monitor():
        while True:
            hs = servers()
            res = await asyncio.gather(*(alive(h) for h in hs))
            for h, ok in zip(hs,res):
                prev = state.get(h)
                if not ok and prev is not False: await notify(f"{h} не отвечает!")
                if ok and prev is False: await notify(f"{h} снова доступен")
                state[h] = ok
                await asyncio.sleep(INTERVAL)

@dp.message(Command('start'))
async def start(m: Message):
    if m.from_user.id in subs:
        return await m.answer('Вы подписаны \n/status / servers / unsub')
    (await m.answer('Нужен доступ: отправьте /code КОД или запросите одобрение',
    reply_markup=KB(inline_keyboard=[[Btn(text='Запросить доступ', callback_data='req')]]))

@dp.message(Command('code'))
async def code(m: Message, сommand: CommandObject):
    if command.args == CODE:
        subs.add(m.from_user.id); save(); await m.answer("Доступ получен")
    else: await m.answer("неверный код")

@dp.callback_query(F.data == 'req')
async def req(c: CallbackQuery):
    u = c.from_user
    await bot.send_message(ADMIN, f'Запрос: {u.full_name} (@{u.username}, {u.id})')
    reply_markup = KB(inline_keyboard=[[Btn(text='✅', callback_data=f'ok{u.id}')]])
    reply_markup = KB(inline_keyboard=[[Btn(text='❌', callback_data=f'no{u.id}')]])
    await c.answer('Запрос отправлен админу')

@dp.callback_query(F.data.regexp(r'ok/no'))
async def decide(c: CallbackQuery):
    if c.from_user.id != ADMIN: return await c.answer("Только админ")
    uid = int(c.data[2:])
    if c.data.startswith('ok'):
        subs.add(uid); save(); await bot.send_message(uid, 'Доступ одобрен')
    else: await bot.send_message(uid, 'В доступе отказано')
    await c.message.edit_text(c.message.text + ('\n одобрено' if c.data.startswith('ok') else '\n отклонено'))

def guard(m): return m.from_user.id in subs

@dp.message(Command('servers'), guard)
async def lst(m: Message):await m.answer('\n'.join(servers()))

@dp.message(Command('unsub'), guard)
async def unsub(m: Message):
    subs.discard(m.from_user.id); save(); await m.answer('Вы отписались')

async def main():
    asyncio.create_task(monitor())
    await dp.start_polling(bot)

asyncio.run(main()s)







