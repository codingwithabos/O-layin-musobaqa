# Test uchun bot — PostgreSQL versiya

Aiogram 3, SQLAlchemy async va PostgreSQL asosida yaratilgan Telegram test bot.

## Imkoniyatlar

- Ism-familiya, tug‘ilgan sana va 2 ta majburiy telefon raqami bilan ro‘yxatdan o‘tish
- 20 ta kompyuter savodxonligi testi
- Har bir Telegram akkaunti uchun testni faqat bir marta ishlash
- Bot qayta ishga tushganda testni qolgan joyidan davom ettirish
- Admin login/parol orqali kirish
- Test tugashi bilan natija va barcha tanlangan javoblarni adminlarga yuborish
- Foydalanuvchilar va natijalarni ko‘rish
- Natijalarni Excel faylga chiqarish
- Railway PostgreSQL bilan doimiy ma’lumot saqlash

## Muhim o‘zgarish

Bu versiya SQLite emas, PostgreSQL ishlatadi. `DATABASE_URL` majburiy.
Railway `postgresql://...` yoki `postgres://...` formatidagi URL bersa, bot uni avtomatik ravishda `postgresql+asyncpg://...` formatiga aylantiradi.

## Windows PowerShell orqali ishga tushirish

Kompyuterda PostgreSQL o‘rnatilgan va baza yaratilgan bo‘lishi kerak.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python main.py
```

`.env` namunasi:

```env
BOT_TOKEN=BOT_TOKENINGIZ
ADMIN_LOGIN=admin
ADMIN_PASSWORD=mustahkam_parol
DATABASE_URL=postgresql+asyncpg://postgres:PAROL@localhost:5432/computer_test_bot
```

## Railway’ga joylash

1. Loyihani GitHub’ga push qiling.
2. Railway’da GitHub repository’dan yangi service yarating.
3. Railway loyihasiga PostgreSQL service qo‘shing.
4. Bot service ichidagi `Variables` bo‘limiga kiriting:

```env
BOT_TOKEN=BOT_TOKENINGIZ
ADMIN_LOGIN=admin
ADMIN_PASSWORD=mustahkam_parol
DATABASE_URL=${{Postgres.DATABASE_URL}}
```

PostgreSQL service nomi `Postgres` bo‘lmasa, `${{Postgres.DATABASE_URL}}` ichidagi `Postgres` qismini Railway’dagi haqiqiy service nomiga almashtiring.

`railway.json` start command sifatida quyidagini ishlatadi:

```bash
python main.py
```

Bot ishga tushganda PostgreSQL’ga ulanishni bir necha marta tekshiradi va barcha jadvallarni avtomatik yaratadi.

## Admin ishlatishi

Bot menyusidan `🔐 Admin` tugmasini bosing va `.env`/Railway Variables ichidagi login-parolni kiriting.
Muvaffaqiyatli kirgan admin bazaga saqlanadi va keyingi test natijalarini oladi.

Admin menyusi:

- `👥 Foydalanuvchilar`
- `📊 Natijalar`
- `📤 Excel hisobot`
- `🚪 Chiqish`

## Eslatma

Eski SQLite `.db` faylidagi ma’lumotlar PostgreSQL’ga avtomatik ko‘chirilmaydi. Ushbu ZIP ichida tayyor SQLite baza bo‘lmagani uchun Railway’da yangi PostgreSQL jadvallari avtomatik yaratiladi.
