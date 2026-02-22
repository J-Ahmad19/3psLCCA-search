import sqlite3
import os

class MaterialDatabaseManager:
    def __init__(self, db_folder="user_databases"):
        self.db_folder = db_folder
        if not os.path.exists(self.db_folder):
            os.makedirs(self.db_folder)
            
        self.master_db_path = os.path.join(self.db_folder, "Master_Library.db")
        self.init_db()

    def init_db(self):
        try:
            # Using 'with' automatically commits on success and handles closures
            with sqlite3.connect(self.master_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS library_names (
                        name TEXT PRIMARY KEY
                    )
                ''')
                cursor.execute("INSERT OR IGNORE INTO library_names (name) VALUES ('Default_Library')")
                
                # FIXED: The UNIQUE constraint is now just the material and the library.
                # This ensures INSERT OR REPLACE accurately updates the material if the rate/units change.
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS saved_materials (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        material_name TEXT NOT NULL,
                        unit TEXT,
                        rate REAL,
                        rate_source TEXT,
                        carbon_emission TEXT,
                        carbon_source TEXT,
                        carbon_unit TEXT,
                        conversion_factor TEXT,
                        category TEXT,
                        library_name TEXT,
                        FOREIGN KEY(library_name) REFERENCES library_names(name),
                        UNIQUE(material_name, library_name)
                    )
                ''')
        except sqlite3.Error as e:
            print(f"❌ Init DB Error: {e}")

    def get_available_databases(self):
        try:
            with sqlite3.connect(self.master_db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM library_names ORDER BY name ASC")
                rows = cursor.fetchall()
                return [{"name": row[0], "path": self.master_db_path} for row in rows]
        except sqlite3.Error as e:
            print(f"❌ Get DBs Error: {e}")
            return []

    def create_new_database(self, db_name):
        clean_name = "".join(x for x in db_name if x.isalnum() or x in "_- ")
        if not clean_name: 
            clean_name = "New_Library"
            
        try:
            with sqlite3.connect(self.master_db_path) as conn:
                conn.execute("INSERT INTO library_names (name) VALUES (?)", (clean_name,))
        except sqlite3.IntegrityError:
            print(f"⚠️ DB Warning: Library '{clean_name}' already exists.")
        except sqlite3.Error as e:
            print(f"❌ Create DB Error: {e}")
            
        return self.master_db_path

    def search_all_databases(self, query):
        results = []
        try:
            with sqlite3.connect(self.master_db_path) as conn:
                cursor = conn.cursor()
                sql = "SELECT material_name, library_name FROM saved_materials WHERE material_name LIKE ? LIMIT 20"
                cursor.execute(sql, (f'%{query}%',))
                
                for row in cursor.fetchall():
                    results.append({
                        'name': row[0], 
                        'db_name': row[1],
                        'db_path': self.master_db_path
                    })
        except sqlite3.Error as e:
            print(f"❌ Search Error: {e}")
            
        return results

    def get_material_details(self, name):
        try:
            with sqlite3.connect(self.master_db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                cursor.execute("SELECT * FROM saved_materials WHERE material_name = ?", (name,))
                row = cursor.fetchone()
                
                if row:
                    data = dict(row)
                    # Map db columns back to UI keys
                    data['origin_db_name'] = row['library_name']
                    data['rate_src'] = row['rate_source']
                    data['carbon_emission_units'] = row['carbon_unit']
                    return data
        except sqlite3.Error as e:
            print(f"❌ Get Details Error: {e}")
            
        return None

    def save_material(self, data, library_name):
        """Saves a material dictionary into the selected SQLite library."""
        try:
            # Safely cast the rate to float to prevent ValueError crashes
            raw_rate = data.get("rate", 0)
            try:
                rate_val = float(raw_rate) if raw_rate else 0.0
            except ValueError:
                rate_val = 0.0

            with sqlite3.connect(self.master_db_path) as conn:
                cursor = conn.cursor()
                
                sql = '''
                    INSERT OR REPLACE INTO saved_materials (
                        material_name, unit, rate, rate_source, 
                        carbon_emission, carbon_source, carbon_unit, 
                        conversion_factor, category, library_name
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                '''
                
                values = (
                    data.get("type", "Unknown Material"),
                    data.get("unit", ""),
                    rate_val,
                    data.get("rate_data_source", ""),
                    data.get("carbon_emission", ""),
                    data.get("carbon_source", ""),
                    data.get("carbon_unit", ""),
                    data.get("conversion_factor", ""),
                    data.get("category", ""),                
                    library_name                             
                )
                
                cursor.execute(sql, values)
                print(f"✅ DB: Saved '{values[0]}' successfully to '{library_name}'.")
                return True
                
        except Exception as e:
            print(f"❌ DB: Failed to save material: {e}")
            return False