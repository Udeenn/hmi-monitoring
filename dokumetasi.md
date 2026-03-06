# 📊 Arsitektur & Alur Pengambilan Data (Topologi Sistem)

Sistem ini dirancang dengan **topologi pemisahan beban** antara:

- **Visualisasi real-time** (HMI)
- **Pencatatan riwayat jangka panjang** (Mini PC / Server)

Pendekatan ini memungkinkan sistem tetap **stabil untuk monitoring operasional** sekaligus **menyimpan histori data sensor untuk analisis**.

---

## 🧭 Diagram Topologi Sistem

```mermaid
graph TD
    %% Definisi Komponen Lapis Fisik
    subgraph Lapis Fisik (Edge)
        S1[SENSOR ID 01]
        S2[SENSOR ID 02]
        S3[SENSOR ID 03]
        S4[SENSOR ID 04]
        S5[SENSOR ID 05]
    end

    %% Definisi Gateway
    RTU[RTU / Gateway Gateway<br>IP 192.168.1.***<br>PORT 502]

    %% Definisi HMI
    HMI[HMI SCADA HAIWELL]

    %% Definisi Mini PC / Server
    subgraph MINI PC (Data Logger)
        PY[file python:<br>data_logger.py]
        CONN[Connector:<br>psycopg2]
        DB[(Database:<br>PostgreSQL)]
    end

    %% Relasi Alur Data
    S1 --> RTU
    S2 --> RTU
    S3 --> RTU
    S4 --> RTU
    S5 --> RTU

    RTU ==>|Modbus TCP| HMI
    
    PY -. "Tembak IP RTU (Register & Device ID)" .-> RTU
    PY -. "Parsing Suhu & Kelembaban" .-> CONN
    CONN -. "Insert Data" .-> DB

    %% Styling
    style RTU fill:#f9f9f9,stroke:#333,stroke-width:2px
    style HMI fill:#e1f5fe,stroke:#0288d1,stroke-width:2px
    style PY fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    style DB fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
📝 Penjelasan Alur Sistem
1️⃣ Titik Kumpul Sensor (RTU)

Seluruh sensor (ID 01 hingga 05) terhubung secara fisik melalui antarmuka serial menuju perangkat RTU/Gateway.

Perangkat RTU ini akan:

Membuka Port 502

Menggunakan IP lokal (misal: 192.168.1.xxx)

Mengizinkan komunikasi menggunakan Modbus TCP

RTU bertindak sebagai penghubung antara sensor fisik dengan sistem jaringan.

2️⃣ Jalur Visualisasi Utama (HMI SCADA)

Perangkat HMI Haiwell SCADA akan menarik data secara langsung dari RTU menggunakan protokol Modbus TCP.

Karakteristik jalur ini:

Bersifat independen

Bersifat real-time

Digunakan untuk monitoring operasional di ruang server

Sehingga operator dapat melihat kondisi sensor secara langsung tanpa bergantung pada database.

3️⃣ Jalur Pencatatan Sejarah (Mini PC / Python)

Selain untuk visualisasi, sistem juga memiliki jalur khusus untuk pencatatan histori data sensor.

Komponen utama jalur ini adalah:

📄 data_logger.py

Script Python yang berjalan di Mini PC secara background.

Fungsi utama:

Mengakses IP RTU

Membaca register Modbus

Mengidentifikasi Device ID sensor

Mengambil data:

Temperature

Humidity

🔌 psycopg2

Library Python yang berfungsi sebagai connector PostgreSQL.

Perannya adalah menjembatani komunikasi antara:

Python Application → PostgreSQL Database
🗄️ Database PostgreSQL

Database digunakan untuk menyimpan data histori sensor.

Data yang tersimpan dapat digunakan untuk:

Analisis tren suhu dan kelembaban

Pelaporan bulanan

Audit data sensor

Sistem monitoring berbasis dashboard

📡 Dokumentasi API
Modbus RTU → PostgreSQL

Aplikasi backend berbasis Python FastAPI digunakan untuk:

Membaca data dari sensor suhu dan kelembaban

Mengambil data melalui Modbus RTU via TCP Gateway

Menyimpan data ke PostgreSQL

Menyediakan REST API berbentuk JSON

Sehingga sistem lain dapat mengonsumsi data secara real-time.

🛠️ Persyaratan Sistem (Prerequisites)

Pastikan server Ubuntu sudah memiliki komponen berikut:

Python 3

PIP

PostgreSQL (Minimal versi 12)

Selain itu pastikan:

Database bernama hmi_monitoring sudah dibuat

User postgres memiliki password yang sesuai dengan konfigurasi pada kode

⚠️ Konfigurasi Hardware (WAJIB DIBACA)

Sebelum menjalankan aplikasi, pastikan Anda menyesuaikan konfigurasi perangkat keras di dalam file:

main.py

Jika tidak disesuaikan, kemungkinan akan terjadi:

Connection Timeout

Data sensor tidak valid (garbage value)

🌐 Konfigurasi Gateway Modbus
IP Address & Port

Pastikan server Ubuntu berada pada jaringan yang sama dengan gateway.

RTU_IP = "192.168.1.252"  # Sesuaikan dengan IP Gateway
RTU_PORT = 502            # Port standar Modbus TCP
Device ID (Slave ID)

Secara default aplikasi membaca 3 sensor dengan ID:

1, 2, 3

Jika jumlah sensor berbeda, ubah pada fungsi:

for uid in [1, 2, 3]:

Sesuaikan dengan Slave ID fisik sensor.

📦 Mapping Register Sensor

Fungsi yang mengatur pembacaan register:

fetch_raw_data(uid)
Sensor ID 1

Register mulai dari 0

Urutan data:

Humidity → Temperature
Sensor ID 2 dan 3

Register mulai dari 1

Urutan data:

Temperature → Humidity

Jika di masa depan sensor diganti dengan tipe lain, bagian mapping register ini yang pertama harus disesuaikan.

🚀 Cara Menjalankan di Ubuntu (Development Mode)
1️⃣ Instalasi Library Python

Jalankan perintah berikut di terminal:

sudo apt update
sudo apt install python3-pip -y

pip3 install fastapi uvicorn pyModbusTCP psycopg2-binary

Jika menggunakan Ubuntu 24.04 atau lebih baru, gunakan:

--break-system-packages

atau gunakan virtual environment (venv).

2️⃣ Menjalankan Program

Masuk ke direktori tempat file main.py berada.

python3 main.py
3️⃣ Monitoring Terminal

Jika berhasil, terminal akan menampilkan log berikut:

INFO:ModbusAPI_PG:Database PostgreSQL & Tabel siap digunakan.
INFO: Application startup complete.
INFO: Uvicorn running on http://0.0.0.0:8000

⚠️ Jangan menutup terminal, karena aplikasi akan berhenti jika terminal ditutup.

🌍 Endpoint API

Setelah aplikasi berjalan, akses endpoint berikut dari browser dalam jaringan yang sama.

📊 Mengambil Data Sensor
http://<IP_UBUNTU>:8000/api/sensors

Setiap kali endpoint ini diakses:

Sistem membaca data dari Modbus

Data disimpan ke PostgreSQL

Response dikirim dalam bentuk JSON

📘 Dokumentasi API (Swagger)
http://<IP_UBUNTU>:8000/docs
📗 Dokumentasi API (ReDoc)
http://<IP_UBUNTU>:8000/redoc
🧩 Struktur Modul Program
init_db()

Fungsi untuk melakukan migrasi tabel otomatis saat aplikasi pertama kali dijalankan.

get_db_connection()

Menangani koneksi stabil ke server PostgreSQL.

fetch_raw_data(uid)

Fungsi yang bertanggung jawab untuk:

Menghubungkan ke Gateway Modbus TCP

Membaca register mentah

Mengubah data menjadi nilai suhu dan kelembaban yang dapat dibaca manusia

simpan_ke_db(metrics_data)

Fungsi ini:

Memisahkan data sensor

Menyimpannya ke dalam tabel relasional:

master_sensors

sensor_metrics

📦 Ringkasan Arsitektur Sistem

Secara umum sistem terdiri dari tiga lapisan utama:

Layer	Komponen	Fungsi
Edge Layer	Sensor	Mengukur suhu dan kelembaban
Gateway Layer	RTU / Modbus TCP	Menghubungkan sensor ke jaringan
Application Layer	Python + FastAPI	Mengambil, memproses, dan menyimpan data
Storage Layer	PostgreSQL	Penyimpanan histori sensor

Dengan arsitektur ini sistem mampu menyediakan:

Monitoring real-time

Penyimpanan data historis

Integrasi API berbasis JSON

Skalabilitas untuk penambahan sensor di masa depan