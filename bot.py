import os
import logging
import asyncio
import threading
import sys
import random
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

# --- CONFIGURAÇÃO ---
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
PORT = int(os.environ.get("PORT", 8080))

if not TOKEN:
    print("ERRO: A variável de ambiente TELEGRAM_BOT_TOKEN não foi definida!")
    sys.exit(1)

# Configuração de Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# --- DADOS MOTIVACIONAIS ---
QUOTES_HARD_WORK = [
    "Trabalhe duro em silêncio, deixe que o seu sucesso seja o seu barulho.",
    "O único lugar onde o sucesso vem antes do trabalho é no dicionário.",
    "As oportunidades geralmente estão disfarçadas de trabalho duro, por isso a maioria das pessoas não as reconhece.",
    "Não pare quando estiver cansado. Pare quando tiver terminado."
]

QUOTES_FUTURE = [
    "A melhor maneira de prever o futuro é criá-lo.",
    "Seu futuro é criado pelo que você faz hoje, não amanhã.",
    "Trabalhe agora, aproveite amanhã. A liberdade é conquistada através da disciplina.",
    "A dor da disciplina é muito menor do que a dor do arrependimento."
]

DEFAULT_REMINDER_TEXT = "Não seja preguiçoso! Trabalhe agora para se aposentar logo. Trabalhe agora e aproveite o amanhã. Trabalhe hoje e conquiste a liberdade de amanhã! 🔥"

# --- LÓGICA DO BOT ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sauda o usuário e configura o ciclo automático de 3 horas."""
    user = update.effective_user
    chat_id = update.effective_chat.id
    
    # Remove agendamentos existentes para este usuário para evitar duplicatas
    current_jobs = context.job_queue.get_jobs_by_name(str(chat_id))
    for job in current_jobs:
        job.schedule_removal()

    # Agenda a notificação recorrente de 3 horas "Não seja preguiçoso"
    context.job_queue.run_repeating(
        send_auto_reminder, 
        interval=timedelta(hours=3), 
        first=10, # Primeiro em 10 segundos
        chat_id=chat_id, 
        name=str(chat_id)
    )

    welcome_text = (
        f"Bem-vindo {user.first_name}! 🚀\n\n"
        "Eu sou o seu Guardião da Produtividade. Vou te acompanhar a cada 3 horas para garantir que você não esteja procrastinando.\n\n"
        "**Status Atual:** Lembretes automáticos de 3 horas estão ATIVOS.\n\n"
        "Precisa de um incentivo específico? Use os botões abaixo:"
    )
    
    await update.message.reply_text(welcome_text, reply_markup=get_main_keyboard(), parse_mode='Markdown')

def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("🕒 30 Min: Verificar Tarefa", callback_data="remind_30m")],
        [InlineKeyboardButton("💪 1 Hr: Incentivo de Trabalho", callback_data="remind_1h")],
        [InlineKeyboardButton("🌅 3 Hrs: Visão de Futuro", callback_data="remind_3h")]
    ]
    return InlineKeyboardMarkup(keyboard)

async def send_auto_reminder(context: ContextTypes.DEFAULT_TYPE):
    """A notificação recorrente de 3 horas."""
    job = context.job()
    await context.bot.send_message(
        chat_id=job.chat_id, 
        text=DEFAULT_REMINDER_TEXT,
        reply_markup=get_main_keyboard()
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lida com solicitações de lembrete personalizadas."""
    query = update.callback_query
    await query.answer()
    chat_id = update.effective_chat.id
    data = query.data

    if data == "remind_30m":
        seconds = 30 * 60
        msg = "Entendido. Vou verificar se você concluiu sua tarefa em 30 minutos. Mãos à obra! ⏱️"
        context.job_queue.run_once(alarm_30m, seconds, chat_id=chat_id)
        
    elif data == "remind_1h":
        seconds = 60 * 60
        msg = "Temporizador de uma hora definido. Prepare-se para uma frase de motivação. Foco! 🧠"
        context.job_queue.run_once(alarm_1h, seconds, chat_id=chat_id)
        
    elif data == "remind_3h":
        seconds = 3 * 60 * 60
        msg = "Temporizador de três horas definido. Vou te lembrar do futuro que você está construindo. 🏗️"
        context.job_queue.run_once(alarm_3h, seconds, chat_id=chat_id)

    await query.edit_message_text(f"{query.message.text}\n\n✅ **{msg}**", parse_mode='Markdown', reply_markup=get_main_keyboard())

# --- CALLBACKS DE ALARME ---

async def alarm_30m(context: ContextTypes.DEFAULT_TYPE):
    job = context.job()
    await context.bot.send_message(job.chat_id, "🔔 **CHECK-IN:** Você concluiu a tarefa de hoje? Sem desculpas!", parse_mode='Markdown')

async def alarm_1h(context: ContextTypes.DEFAULT_TYPE):
    job = context.job()
    quote = random.choice(QUOTES_HARD_WORK)
    await context.bot.send_message(job.chat_id, f"💪 **INCENTIVO DE TRABALHO DURO:**\n\n\"{quote}\"", parse_mode='Markdown')

async def alarm_3h(context: ContextTypes.DEFAULT_TYPE):
    job = context.job()
    quote = random.choice(QUOTES_FUTURE)
    await context.bot.send_message(job.chat_id, f"🌅 **VISÃO DE FUTURO:**\n\n\"{quote}\"\n\nTrabalhe agora e aproveite o amanhã!", parse_mode='Markdown')

# --- RENDER HEALTH CHECK ---
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/plain')
        self.end_headers()
        self.wfile.write(b"O Bot de Produtividade esta ativo")
    def log_message(self, format, *args): return

def run_health_check():
    httpd = HTTPServer(('0.0.0.0', PORT), HealthCheckHandler)
    httpd.serve_forever()

# --- MAIN ---
async def main():
    threading.Thread(target=run_health_check, daemon=True).start()
    
    # Inicializa a aplicação com JobQueue
    application = ApplicationBuilder().token(TOKEN).build()

    # Handlers
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CallbackQueryHandler(button_handler))

    async with application:
        await application.initialize()
        await application.start()
        logger.info(f"Bot de Produtividade iniciado na porta {PORT}")
        await application.updater.start_polling()
        while True:
            await asyncio.sleep(1)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot offline.")
