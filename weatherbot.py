import logging
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
    ConversationHandler
)
import aiohttp
import asyncio

# --- Настройки ---
from dotenv import load_dotenv
import os

load_dotenv()  # ← Эта строка загружает переменные из .env

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

# Этапы диалога
ASK_GENDER, ASK_CITY = range(2)

# Включаем логирование
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Команда /start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я помогу тебе одеться по погоде. Сначала скажи, ты мужчина или женщина? (Напиши 'мужчина' или 'женщина')"
    )
    return ASK_GENDER

# Получение пола
async def get_gender(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw_text = update.message.text  # сохраним оригинальный текст
    gender = raw_text.strip().lower()

    logger.info(f"Получено сообщение: '{raw_text}' → после обработки: '{gender}'")

    if gender in ['мужчина', 'женщина']:
        context.user_data['gender'] = gender
        await update.message.reply_text("Отлично! Теперь напиши город, в котором хочешь узнать погоду:")
        return ASK_CITY
    else:
        await update.message.reply_text("Пожалуйста, напиши 'мужчина' или 'женщина'.")
        return ASK_GENDER

# Получение города и рекомендация одежды

async def get_city_and_recommend(update: Update, context: ContextTypes.DEFAULT_TYPE):
    city = update.message.text.strip()
    context.user_data['city'] = city

    await update.message.reply_text("🔍 Получаю погоду...")

    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={OPENWEATHER_API_KEY}&units=metric&lang=ru"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as response:
                if response.status == 401:
                    await update.message.reply_text("❌ Ошибка: неверный API-ключ OpenWeatherMap. Обратитесь к разработчику.")
                    return ConversationHandler.END

                if response.status != 200:
                    await update.message.reply_text(
                        f"❌ Не удалось найти город '{city}'. Попробуй написать по-английски (например, Moscow)."
                    )
                    return ASK_CITY

                data = await response.json()

                temp = data['main']['temp']
                description = data['weather'][0]['description']
                feels_like = data['main']['feels_like']

                outfit = recommend_outfit(temp, description)

                message = (
                    f"🌤 Погода в {city}:\n"
                    f"Температура: {temp:.1f}°C (ощущается как {feels_like:.1f}°C)\n"
                    f"Условия: {description}\n\n"
                    f"👔 Рекомендую надеть:\n{outfit}"
                )
                await update.message.reply_text(message)

    except asyncio.TimeoutError:
        await update.message.reply_text("⚠️ Сервер погоды не отвечает. Попробуй через минуту.")
    except aiohttp.ClientError as e:
        logger.error(f"Ошибка подключения к OpenWeather: {e}")
        await update.message.reply_text("🌐 Проблема с подключением к сервису погоды.")
    except Exception as e:
        logger.error(f"Неожиданная ошибка: {e}")
        await update.message.reply_text("Произошла неожиданная ошибка. Попробуй позже.")

    return ConversationHandler.END

# Функция рекомендации одежды
def recommend_outfit(temp, weather_desc):
    # Простая логика по температуре
    if temp >= 25:
        return "лёгкая футболка или майка, шорты, солнцезащитные очки, кепка. Не забудь воду!"
    elif temp >= 18:
        return "футболка или лёгкая кофта, джинсы или брюки, лёгкая обувь."
    elif temp >= 10:
        return "тёплая кофта или свитер, джинсы, лёгкая куртка или ветровка."
    elif temp >= 0:
        return "свитер, джинсы, тёплая куртка или пальто, шапка и перчатки при ветре."
    elif temp >= -10:
        return "тёплый свитер, плотные джинсы или брюки, зимняя куртка, шапка, перчатки, шарф."
    else:
        return "термобельё, толстый свитер, зимняя куртка, шапка, перчатки, шарф, тёплая обувь."

    # Можно добавить учёт дождя/снега, но для простоты ограничимся температурой

# Команда /cancel
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Диалог отменён. Напиши /start, чтобы начать заново.")
    return ConversationHandler.END

# Основная функция
def main():
    application = Application.builder().token(TELEGRAM_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            ASK_GENDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_gender)],
            ASK_CITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_city_and_recommend)],
        },
        fallbacks=[CommandHandler('cancel', cancel)]
    )

    application.add_handler(conv_handler)

    # Запуск бота
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()