import sqlite3
import uuid
import time

# Initialize local SQLite database for the Job Ledger
def init_db():
    conn = sqlite3.connect('job_ledger.db')
    cursor = conn.cursor()
    # Create ledger table with a unique constraint on job_key to ensure idempotency
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS job_ledger (
            job_key TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            payload TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Simulate processing a sync job from Dialer to CRM idempotently
def process_dialer_sync(job_key, payload):
    conn = sqlite3.connect('job_ledger.db')
    cursor = conn.cursor()
    
    try:
        # Attempt to insert the job key with 'PENDING' status
        # If the job_key already exists, an IntegrityError will be raised (Duplicate prevention)
        cursor.execute(
            "INSERT INTO job_ledger (job_key, status, payload) VALUES (?, ?, ?)",
            (job_key, 'PENDING', payload)
        )
        conn.commit()
        
        print(f"[NEW] Job {job_key} accepted. Syncing payload to CRM: {payload}...")
        time.sleep(0.5) # Simulate network/CRM latency
        
        # Update status to COMPLETED
        cursor.execute(
            "UPDATE job_ledger SET status = ? WHERE job_key = ?",
            ('COMPLETED', job_key)
        )
        conn.commit()
        print(f"[SUCCESS] Job {job_key} successfully processed and marked COMPLETED.")
        
    except sqlite3.IntegrityError:
        # Idempotency safeguard triggered: job was already attempted or processed
        cursor.execute("SELECT status FROM job_ledger WHERE job_key = ?", (job_key,))
        row = cursor.fetchone()
        current_status = row[0] if row else "UNKNOWN"
        
        print(f"[IDEMPOTENT CAUGHT] Duplicate request for job {job_key}. Current status: {current_status}. Skipping execution.")
    
    finally:
        conn.close()

if __name__ == '__main__':
    init_db()
    
    # Generate a deterministic or retry-driven unique key for a call event
    # In real scenarios, dialer sends a unique event ID or hash of call_id + timestamp
    sample_job_key = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'call_record_12345'))
    payload_data = '{"call_id": 12345, "duration": 120, "status": "completed"}'
    
    print("--- First Request (Normal Flow) ---")
    process_dialer_sync(sample_job_key, payload_data)
    
    print("\n--- Second Request (Simulating Network Retry / Duplicate Request) ---")
    process_dialer_sync(sample_job_key, payload_data)
