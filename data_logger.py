import time
import logging
import psycopg2
from pyModbusTCP.client import ModbusClient

# Setup Logging dengan penunjuk waktu agar rapi di file log sistem
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("ModbusLogger")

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
    'password': '*********',  # Password yang kamu berikan sebelumnya
    'dbname': 'hmi_monitoring'
}

def get_db_connection():
    try:
        return psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        logger.error(f"Koneksi PostgreSQL Gagal: {e}")
        return None

def init_db():
    """Membuat tabel jika belum ada (Dijalankan sekali saat script mulai)"""
    conn = get_db_connection()
    if conn:
        try:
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
            logger.info("Database & Tabel PostgreSQL terverifikasi.")
        except Exception as e:
            logger.error(f"Gagal inisialisasi tabel: {e}")
        finally:
            conn.close()

def fetch_sensor(uid):
    """Fungsi pembaca Modbus dengan logika Smart Mapping"""
    client = ModbusClient(host=RTU_IP, port=RTU_PORT, unit_id=uid, auto_open=True, timeout=3.0)
    start_address = 0 if uid == 1 else 1
    
    try:
        data = client.read_input_registers(start_address, 2)
        if data:
            if uid == 1:
                h, t = data[0]/10.0, data[1]/10.0
            else:
                t, h = data[0]/10.0, data[1]/10.0
            return t, h
    except Exception as e:
        logger.warning(f"Gagal baca Sensor ID {uid}: {e}")
    finally:
        client.close() # Pastikan koneksi Modbus selalu ditutup setelah membaca
        
    return None, None

def run_data_logger():
    """Fungsi utama untuk menarik data dan menyimpannya ke database"""
    current_ts = int(time.time())
    
    conn = get_db_connection()
    if not conn:
        logger.error("Lewati siklus ini karena database tidak terhubung.")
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
        
        berhasil_simpan = 0
        
        # Tarik data berurutan untuk menghindari Modbus Collision
        for uid in [1, 2, 3]:
            temp, hum = fetch_sensor(uid)
            
            if temp is not None and hum is not None:
                sensor_name = f"RNT0{uid}"
                
                # Insert ke Master (Hanya masuk jika belum ada)
                cursor.execute(master_query, (
                    sensor_name, CUSTOMER_ID, CITY_ID, HOST_CLIENT, 
                    LOCATION_NAME, SENSOR_TYPE, uid
                ))
                
                # Insert Log Suhu
                cursor.execute(log_query, (sensor_name, current_ts, temp, hum))
                berhasil_simpan += 1
                
        conn.commit()
        cursor.close()
        
        if berhasil_simpan > 0:
            logger.info(f"Berhasil menyimpan {berhasil_simpan} data sensor ke database.")
            
    except Exception as e:
        logger.error(f"Gagal saat proses SQL: {e}")
    finally:
        conn.close() # Koneksi DB ditutup per siklus agar aman untuk jangka panjang

if __name__ == "__main__":
    logger.info("=== Memulai Modbus Data Logger PT_MULTI ===")
    init_db()
    
    # Perulangan abadi (Infinite Loop)
    while True:
        logger.info("Mulai siklus penarikan data...")
        run_data_logger()
        
        # Tidur selama 60 detik (1 menit) sebelum menarik data lagi
        logger.info("Selesai. Menunggu 60 detik untuk siklus berikutnya...")
        time.sleep(60)