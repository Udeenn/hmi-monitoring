from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pyModbusTCP.client import ModbusClient
from contextlib import asynccontextmanager
import psycopg2
import time
import logging
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ModbusAPI_PG")

# --- KONFIGURASI MODBUS & METADATA ---
RTU_IP = "192.168.1.252"
RTU_PORT = 502
CUSTOMER_ID = RTU_IP
CITY_ID = "CGK"
HOST_CLIENT = "PT_MULTI"
LOCATION_NAME = "Ruang_Server_Utama"
SENSOR_TYPE = "MD02"

# --- KONFIGURASI DATABASE POSTGRESQL ---
DB_CONFIG = {
    'host': 'localhost',
    'user': 'postgres',
    'password': '*********', 
    'dbname': 'hmi_monitoring'
}

def get_db_connection():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logger.error(f"Koneksi PostgreSQL Gagal: {e}")
        return None

def init_db():
    """Membuat tabel otomatis di PostgreSQL jika belum ada"""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS master_sensors (
                sensor_name VARCHAR(50) PRIMARY KEY,
                customer_id VARCHAR(50),
                city_id VARCHAR(50),
                host_client VARCHAR(100),
                location_name VARCHAR(100),
                sensor_type VARCHAR(50),
                slave_id INT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sensor_metrics (
                id BIGSERIAL PRIMARY KEY,
                sensor_name VARCHAR(50) REFERENCES master_sensors(sensor_name),
                record_timestamp INT,
                temperature FLOAT,
                humidity FLOAT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_time ON sensor_metrics(record_timestamp)")
        
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Database PostgreSQL & Tabel siap digunakan.")

# --- FITUR LIFESPAN TERBARU FASTAPI ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Kode di sini berjalan SAAT aplikasi STARTUP
    init_db()
    yield
    # Kode di sini berjalan SAAT aplikasi SHUTDOWN (saat kamu tekan Ctrl+C)
    logger.info("Aplikasi dimatikan dengan aman.")

# Masukkan lifespan ke dalam inisialisasi FastAPI
app = FastAPI(title="Modbus Sensor API - PostgreSQL", lifespan=lifespan)

# agar saat berbeda IP dan port, aplikasi masih bisa berjalan
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def fetch_raw_data(uid):
    client = ModbusClient(host=RTU_IP, port=RTU_PORT, unit_id=uid, auto_open=True, timeout=3.0)
    start_address = 0 if uid == 1 else 1
    
    try:
        data = client.read_input_registers(start_address, 2)
        client.close()
        if data:
            if uid == 1:
                h, t = data[0]/10.0, data[1]/10.0
            else:
                t, h = data[0]/10.0, data[1]/10.0
            return {"temp": t, "hum": h}
    except Exception as e:
        logger.error(f"Gagal baca Modbus ID {uid}: {e}")
    return None

def simpan_ke_db(metrics_data):
    conn = get_db_connection()
    if not conn:
        return
    try:
        cursor = conn.cursor()
        master_query = """
            INSERT INTO master_sensors 
            (sensor_name, customer_id, city_id, host_client, location_name, sensor_type, slave_id) 
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (sensor_name) DO NOTHING
        """

        log_query = """
            INSERT INTO sensor_metrics (sensor_name, record_timestamp, temperature, humidity) 
            VALUES (%s, %s, %s, %s)
        """
        
        for metric in metrics_data:
            tags = metric["tags"]
            fields = metric["fields"]
            sensor_name = metric["name"]
            
            cursor.execute(master_query, (
                sensor_name, CUSTOMER_ID, CITY_ID, tags["host"], 
                tags["name"], tags["type"], int(tags["slave_id"])
            ))
            
            cursor.execute(log_query, (
                sensor_name, metric["timestamp"], fields["temperature"], fields["humidity"]
            ))
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Data berhasil disimpan ke PostgreSQL!")
    except Exception as e:
        logger.error(f"Gagal insert ke PostgreSQL: {e}")

@app.get("/api/sensors")
async def get_sensors():
    current_ts = int(time.time())
    metrics_list = []
    
    for uid in [1, 2, 3]:
        raw = fetch_raw_data(uid)
        if raw:
            sensor_metric = {
                "name": f"RNT0{uid}",
                "timestamp": current_ts,
                "tags": {
                    "host": HOST_CLIENT,
                    "name": LOCATION_NAME,
                    "type": SENSOR_TYPE,
                    "slave_id": str(uid)
                },
                "fields": {
                    "temperature": raw["temp"],
                    "humidity": raw["hum"]
                }
            }
            metrics_list.append(sensor_metric)

    if metrics_list:
        simpan_ke_db(metrics_list)

    return {
        "customer_id": CUSTOMER_ID,
        "city_id": CITY_ID,
        "metrics": metrics_list
    }

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000)