import sqlite3
import json
import sys

DB = 'mpkitsw.db'

def main():
    try:
        conn = sqlite3.connect(DB)
        cur = conn.cursor()

        print('Connected to', DB)

        # show table list
        print('\nTables:')
        for row in cur.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            print(' ', row[0])

        print('\nSchema for patients:')
        try:
            for r in cur.execute("PRAGMA table_info(patients)"):
                print(' ', r)
        except Exception as e:
            print('  (could not read schema)', e)

        print('\nFirst 10 rows:')
        try:
            rows = cur.execute('SELECT id,patient_id,rank,score,priority,uploaded_at FROM patients LIMIT 10').fetchall()
            print('  fetched', len(rows), 'rows')
            for r in rows:
                print(' ', r)
        except Exception as e:
            print('  ERROR reading rows:', e)

        print('\nDuplicate patient_id counts:')
        try:
            dups = cur.execute("SELECT patient_id, COUNT(*) c FROM patients GROUP BY patient_id HAVING c>1").fetchall()
            print('  found', len(dups), 'duplicates')
            for d in dups:
                print(' ', d)
        except Exception as e:
            print('  ERROR checking duplicates:', e)

    except Exception as e:
        print('ERROR connecting to DB:', e)
        sys.exit(1)

if __name__ == '__main__':
    main()
