import os

FFMPEG_PATH = r"C:\Users\HP\Downloads\ffmpeg-8.1.2-full_build\bin"
os.environ["PATH"] += os.pathsep + FFMPEG_PATH

from pydub import AudioSegment
AudioSegment.converter = os.path.join(FFMPEG_PATH, "ffmpeg.exe")
AudioSegment.ffprobe = os.path.join(FFMPEG_PATH, "ffprobe.exe")

import telebot
import sqlite3
import pytesseract
from PIL import Image
import re
import cv2
import numpy as np
import threading
from datetime import datetime
import speech_recognition as sr
from flask import Flask, request, render_template_string, redirect, url_for, session

TELEGRAM_TOKEN = '8973406295:AAEbaJBlyQc-lVwsIVith8rLcX-JabH16sY' 
bot = telebot.TeleBot(TELEGRAM_TOKEN)

pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

app = Flask(__name__)
app.secret_key = 'kunci_rahasia_natan'
WEB_USERNAME = 'natan'
WEB_PASSWORD = 'blooms'

def init_db():
    conn = sqlite3.connect('keuangan.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transaksi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipe TEXT,
            nominal INTEGER,
            keterangan TEXT,
            tanggal TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

def tambah_transaksi(tipe, nominal, keterangan):
    conn = sqlite3.connect('keuangan.db')
    cursor = conn.cursor()
    cursor.execute('INSERT INTO transaksi (tipe, nominal, keterangan) VALUES (?, ?, ?)', (tipe, nominal, keterangan))
    conn.commit()
    conn.close()

def hapus_transaksi(id_transaksi):
    conn = sqlite3.connect('keuangan.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM transaksi WHERE id = ?', (id_transaksi,))
    conn.commit()
    conn.close()

def ambil_data_dashboard():
    conn = sqlite3.connect('keuangan.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM transaksi ORDER BY tanggal DESC')
    transaksi = cursor.fetchall()
    
    cursor.execute("SELECT SUM(nominal) FROM transaksi WHERE tipe='Pemasukan'")
    total_masuk = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT SUM(nominal) FROM transaksi WHERE tipe='Pengeluaran'")
    total_keluar = cursor.fetchone()[0] or 0
    
    conn.close()
    return transaksi, total_masuk, total_keluar

@bot.message_handler(commands=['start'])
def send_welcome(message):
    bot.reply_to(message, "⚡ Natan's Wallet udah aktif jar, langsung ketik, foto struk, atau kirim VN pengeluaran/pemasukan nya ya jar!")

@bot.message_handler(content_types=['text'])
def handle_text(message):
    try:
        parts = message.text.split(' ', 2)
        tambah_transaksi(parts[0].capitalize(), int(parts[1]), parts[2])
        bot.reply_to(message, "✅ Siap Jar, Aman aja udah kecatat noh!")
    except:
        bot.reply_to(message, "Format: `Tipe Nominal Keterangan`")

@bot.message_handler(content_types=['photo'])
def handle_photo(message):
    bot.reply_to(message, "Otak bot lagi fokus baca struknya jar... 🔍")
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        image_path = "temp.jpg"
        with open(image_path, "wb") as f: 
            f.write(downloaded_file)
        
        img = cv2.imread(image_path)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 150, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        processed_path = "temp_processed.jpg"
        cv2.imwrite(processed_path, thresh)
        
        try:
            text_hasil = pytesseract.image_to_string(Image.open(processed_path), lang='ind')
        except:
            text_hasil = pytesseract.image_to_string(Image.open(processed_path)) 
        
        pola = r"(?:TOTAL|BAYAR|AMOUNT|JUMLAH)[\s\.]*[:\.]?[\s\.]*(\d+[\.,]?\d*)"
        match = re.search(pola, text_hasil.upper())
        
        if match:
            total_belanja = int(match.group(1).replace('.', '').replace(',', ''))
            tambah_transaksi("Pengeluaran", total_belanja, "Auto-Scan Struk")
            bot.reply_to(message, f"✅ Struk terbaca!\nDitambahkan ke Natan's Wallet sebagai Pengeluaran: Rp{total_belanja}")
        else:
            angka_ditemukan = re.findall(r'\b\d{4,}\b', text_hasil.replace('.', '').replace(',', ''))
            if angka_ditemukan:
                total_belanja = max(map(int, angka_ditemukan))
                tambah_transaksi("Pengeluaran", total_belanja, "Auto-Scan Struk (Tebakan)")
                bot.reply_to(message, f"⚠️ Nominal 'Total' kurang jelas, tapi angka terbesar terbaca.\nDicatat Pengeluaran: Rp{total_belanja}")
            else:
                bot.reply_to(message, "❌ Nominal tidak ketemu. Coba foto struknya lebih tegak dan jelas jar.")
            
        os.remove(image_path)
        os.remove(processed_path)
        
    except Exception as e:
        bot.reply_to(message, f"Terjadi kesalahan saat memproses gambar: {e}")

@bot.message_handler(content_types=['voice'])
def handle_voice(message):
    bot.reply_to(message, "⏳ Lagi dengerin VN-nya jar...")
    try:
        file_info = bot.get_file(message.voice.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        
        with open("voice.ogg", "wb") as f:
            f.write(downloaded_file)
            
        sound = AudioSegment.from_ogg("voice.ogg")
        sound.export("voice.wav", format="wav")
        
        recognizer = sr.Recognizer()
        with sr.AudioFile("voice.wav") as source:
            audio_data = recognizer.record(source)
            text = recognizer.recognize_google(audio_data, language="id-ID")
            
        parts = text.split(' ', 2)
        if len(parts) >= 3:
            tipe = parts[0].capitalize()
            nominal = int(re.sub(r'\D', '', parts[1]))
            keterangan = parts[2]
            tambah_transaksi(tipe, nominal, keterangan)
            bot.reply_to(message, f"✅ Ok Jar, Dicatat {tipe} sebesar Rp{nominal:,} untuk {keterangan}.")
        else:
            bot.reply_to(message, f"⚠️ Teks VN terbaca: '{text}'.\nFormat harus: 'Tipe Nominal Keterangan'.")
            
        os.remove("voice.ogg")
        os.remove("voice.wav")
    except Exception as e:
        bot.reply_to(message, f"❌ Gagal memproses VN: Pastikan ngomongnya jelas ya! (Error detail: {e})")

HEAD_RESOURCES = """
<script src="https://cdn.tailwindcss.com"></script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<style>
    body { font-family: 'Inter', sans-serif; background-color: #FAFAFA; color: #111827; }
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: #E5E7EB; border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: #D1D5DB; }
    .del-btn { opacity: 0; transition: all 0.2s; }
    tr:hover .del-btn { opacity: 1; }
</style>
"""

LOGIN_PAGE = """
<!DOCTYPE html>
<html lang="id">
<head>
    <title>Masuk - Natan's Wallet</title>
    """ + HEAD_RESOURCES + """
</head>
<body class="flex items-center justify-center min-h-screen">
    <div class="w-full max-w-sm p-8 bg-white border border-gray-200 rounded-xl shadow-sm">
        <div class="mb-8">
            <h1 class="text-xl font-semibold tracking-tight">Natan's Digital Wallet</h1>
            <!-- Elemen untuk sapaan dinamis -->
            <p id="greeting" class="text-lg font-medium text-gray-800 mt-2"></p>
            <p class="text-sm text-gray-500 mt-1">Clue: When The Body Suffers, The Spirit?.</p>
        </div>
        <form method="POST" class="space-y-5">
            <div>
                <label class="block mb-1 text-xs font-medium text-gray-600 uppercase tracking-wider">ID Pengguna</label>
                <input type="text" name="username" class="w-full px-3 py-2 text-sm bg-gray-50 border border-gray-200 rounded-md focus:bg-white focus:border-black focus:ring-0 outline-none" autocomplete="off">
            </div>
            <div>
                <label class="block mb-1 text-xs font-medium text-gray-600 uppercase tracking-wider">Kata Sandi</label>
                <input type="password" name="password" class="w-full px-3 py-2 text-sm bg-gray-50 border border-gray-200 rounded-md focus:bg-white focus:border-black focus:ring-0 outline-none">
            </div>
            <button type="submit" class="w-full py-2.5 mt-2 text-sm font-medium text-white bg-black rounded-md hover:bg-gray-800">Akses Dompet</button>
        </form>
    </div>

    <!-- Script JavaScript untuk mengatur sapaan berdasarkan waktu device -->
    <script>
        function updateGreeting() {
            const hour = new Date().getHours();
            let greetingText = "";
            
            // Logika waktu sapaan
            if (hour >= 5 && hour < 12) {
                greetingText = "Good morning";
            } else if (hour >= 12 && hour < 17) {
                greetingText = "Good afternoon";
            } else if (hour >= 17 && hour < 20) {
                greetingText = "Good evening";
            } else {
                greetingText = "Good night";
            }
            
            // Menyisipkan hasil sapaan ke dalam elemen dengan id "greeting"
            document.getElementById("greeting").innerText = greetingText + ", Fajar";
        }
        
        // Memastikan fungsi dijalankan segera setelah halaman selesai dimuat
        window.onload = updateGreeting;
    </script>
</body>
</html>
"""

DASHBOARD_PAGE = """
<!DOCTYPE html>
<html lang="id">
<head>
    <title>Natan's Wallet</title>
    """ + HEAD_RESOURCES + """
</head>
<body class="antialiased">
    <nav class="max-w-4xl mx-auto px-6 py-8 flex justify-between items-center">
        <h1 class="text-lg font-semibold tracking-tight">Natan's Wallet</h1>
        <a href="/logout" class="text-sm text-gray-500 hover:text-black">Keluar</a>
    </nav>

    <main class="max-w-4xl mx-auto px-6 pb-12">
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-10">
            <div class="p-5 bg-white border border-gray-200 rounded-xl shadow-sm">
                <p class="text-xs font-medium text-gray-500 uppercase tracking-wider mb-2">Total Saldo</p>
                <h2 class="text-3xl font-semibold tracking-tight">Rp {{ "{:,}".format(total_masuk - total_keluar).replace(',','.') }}</h2>
            </div>
            <div class="p-5 bg-white border border-gray-200 rounded-xl shadow-sm">
                <p class="text-xs font-medium text-gray-500 uppercase tracking-wider mb-2">Pemasukan</p>
                <p class="text-lg font-medium text-green-600">+Rp {{ "{:,}".format(total_masuk).replace(',','.') }}</p>
            </div>
            <div class="p-5 bg-white border border-gray-200 rounded-xl shadow-sm">
                <p class="text-xs font-medium text-gray-500 uppercase tracking-wider mb-2">Pengeluaran</p>
                <p class="text-lg font-medium text-gray-900">-Rp {{ "{:,}".format(total_keluar).replace(',','.') }}</p>
            </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <div class="lg:col-span-2">
                <h3 class="text-sm font-semibold mb-4">Riwayat Transaksi</h3>
                <div class="bg-white border border-gray-200 rounded-xl shadow-sm overflow-hidden">
                    <ul class="divide-y divide-gray-100">
                        {% for row in data %}
                        <li class="p-4 hover:bg-gray-50 flex justify-between items-center group">
                            <div class="flex items-center gap-4">
                                <div>
                                    <p class="text-sm font-medium text-gray-900">{{ row[3] }}</p>
                                    <p class="text-xs text-gray-500">{{ row[4][:16] }}</p>
                                </div>
                            </div>
                            <div class="flex items-center gap-3">
                                <p class="text-sm font-medium {% if row[1] == 'Pengeluaran' %}text-gray-900{% else %}text-green-600{% endif %}">
                                    {% if row[1] == 'Pengeluaran' %}-{% else %}+{% endif %}Rp {{ "{:,}".format(row[2]).replace(',','.') }}
                                </p>
                                <a href="/hapus/{{ row[0] }}" class="del-btn p-1 text-gray-300 hover:text-red-500">
                                    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"></path></svg>
                                </a>
                            </div>
                        </li>
                        {% endfor %}
                    </ul>
                </div>
            </div>
            <div>
                <h3 class="text-sm font-semibold mb-4">Analisis</h3>
                <div class="bg-white border border-gray-200 rounded-xl shadow-sm p-5">
                    <canvas id="walletChart"></canvas>
                </div>
            </div>
        </div>
    </main>

    <script>
        const ctx = document.getElementById('walletChart');
        new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Masuk', 'Keluar'],
                datasets: [{
                    data: [{{ total_masuk }}, {{ total_keluar }}],
                    backgroundColor: ['#10b981', '#111827']
                }]
            }
        });
    </script>
</body>
</html>
"""

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form.get('username') == WEB_USERNAME and request.form.get('password') == WEB_PASSWORD:
            session['logged_in'] = True
            return redirect(url_for('index'))
        error = "Kredensial tidak valid."
    return render_template_string(LOGIN_PAGE, error=error)

@app.route('/')
def index():
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    transaksi, t_masuk, t_keluar = ambil_data_dashboard()
    return render_template_string(DASHBOARD_PAGE, data=transaksi, total_masuk=t_masuk, total_keluar=t_keluar)

@app.route('/hapus/<int:id_transaksi>')
def hapus(id_transaksi):
    if 'logged_in' not in session:
        return redirect(url_for('login'))
    hapus_transaksi(id_transaksi)
    return redirect(url_for('index'))

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))

def run_flask():
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)

if __name__ == '__main__':
    init_db()
    threading.Thread(target=run_flask).start()
    try:
        bot.remove_webhook()
    except:
        pass
    
    print("Natan's Wallet Bot mulai berjalan...")
    
    import time
    while True:
        try:
            bot.polling(none_stop=True, interval=0, timeout=60)
        except Exception as e:
            print(f"Error polling: {e}, mencoba lagi dalam 5 detik...")
            time.sleep(5)