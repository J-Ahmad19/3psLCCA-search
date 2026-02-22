import os
import json
import pandas as pd
from PySide6.QtCore import QObject, Signal
from utils.search_engine import AdvancedSearchEngine

class SORManager(QObject):
    registry_updated = Signal()

    def __init__(self, data_dir="data"):
        super().__init__()
        self.data_dir = data_dir
        self.registry_path = os.path.join(self.data_dir, "sor_registry.json")
        self.sor_db_dir = os.path.join(self.data_dir, "sorDB")
        
        os.makedirs(self.sor_db_dir, exist_ok=True)
        self.registry = self._load_registry()
        self.active_data = []

    def _load_registry(self):
        if not os.path.exists(self.registry_path):
            default_reg = {"India": {"currency": "INR", "sor": []}}
            with open(self.registry_path, 'w', encoding='utf-8') as f:
                json.dump(default_reg, f, indent=4)
            return default_reg
        with open(self.registry_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def get_regions(self):
        return sorted(list(self.registry.keys()))

    def get_sors_for_region(self, region):
        sors = self.registry.get(region, {}).get("sor", [])
        return [sor["name"] for sor in sors]

    def set_active_sor(self, region, sor_name):
        sors = self.registry.get(region, {}).get("sor", [])
        for sor in sors:
            if sor["name"] == sor_name:
                filepath = os.path.join(self.data_dir, "..", sor["path"].strip("/"))
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        self.active_data = json.load(f)
                    return True, f"Loaded {sor_name}"
                except Exception as e:
                    return False, f"Failed to load: {e}"
        self.active_data = []
        return False, "SOR not found"

    # --- NEW: Getters for Dynamic Dropdowns ---
    def get_categories(self):
        """Returns unique Construction Categories (sheetNames) like Foundation, Sub-Structure."""
        categories = set()
        for block in self.active_data:
            cat = block.get("sheetName")
            if cat: categories.add(cat)
        return sorted(list(categories))

    def get_components_for_category(self, category_name):
        """Returns unique Components (types) like Excavation, Pile under a specific Category."""
        components = set()
        for block in self.active_data:
            if block.get("sheetName") == category_name:
                comp = block.get("type")
                if comp: components.add(comp)
        return sorted(list(components))

    # --- UPDATED: Search Filtered by Category and Component ---
    def perform_search(self, category, component, query):
        if not query:
            return []
            
        results = []
        for block in self.active_data:
            # Filter by Construction Category (e.g., Foundation)
            if category and block.get("sheetName", "") != category:
                continue
            # Filter by Component (e.g., Excavation)
            if component and block.get("type", "") != component:
                continue
                
            for item in block.get("data", []):
                material_name = str(item.get("name", ""))
                if AdvancedSearchEngine.is_match(query, material_name):
                    results.append(item)
                    
        return results[:20]

    def get_detail_by_name(self, category, component, name):
        for block in self.active_data:
            if category and block.get("sheetName", "") != category: continue
            if component and block.get("type", "") != component: continue
            
            for item in block.get("data", []):
                if str(item.get("name", "")) == name:
                    return item
        return None

    # --- UPDATED: Excel Parser for Nested Tables ---
    def upload_sor_from_excel(self, region, state, department, year, name, excel_path):
        try:
            xls = pd.read_excel(excel_path, sheet_name=None, header=None)
            json_structure = []
            
            def clean_val(val):
                if pd.isna(val): return ""
                if isinstance(val, str): return val.strip()
                return val

            for sheet_name, df in xls.items():
                current_category = None
                current_data = []
                
                for idx, row in df.iterrows():
                    col0 = clean_val(row[0] if len(row) > 0 else "")
                    col1 = clean_val(row[1] if len(row) > 1 else "")
                    col2 = clean_val(row[2] if len(row) > 2 else "")
                    col3 = clean_val(row[3] if len(row) > 3 else "")
                    
                    # Skip empty rows
                    if not col0 and not col1 and not col2 and not col3:
                        continue
                        
                    # Skip sub-headers inside the sheet
                    if str(col0).lower() in ["material", "cid#name"]:
                        continue
                        
                    # Detect Component Header (Col 0 has text, but Unit/Rate are blank)
                    if col0 and not col2 and str(col3) == "":
                        if current_category and current_data:
                            json_structure.append({
                                "sheetName": str(sheet_name).strip(),
                                "type": current_category,
                                "data": current_data
                            })
                        current_category = col0
                        current_data = []
                        continue
                        
                    # Parse valid Material Data
                    if current_category and col0:
                        item = {
                            "name": col0,
                            "quantity": col1 if col1 != "" else 1,
                            "unit": col2,
                            "rate": col3,
                            "rate_src": clean_val(row[4] if len(row) > 4 else ""),
                            "carbon_emission": clean_val(row[5] if len(row) > 5 else ""),
                            "carbon_emission_units": clean_val(row[6] if len(row) > 6 else ""),
                            "conversion_factor": clean_val(row[7] if len(row) > 7 else ""),
                            "carbon_emission_src": clean_val(row[8] if len(row) > 8 else ""),
                            "recycleable": clean_val(row[9] if len(row) > 9 else "Non-recyclable")
                        }
                        current_data.append(item)
                        
                # Flush the last category block in the sheet
                if current_category and current_data:
                    json_structure.append({
                        "sheetName": str(sheet_name).strip(),
                        "type": current_category,
                        "data": current_data
                    })
            
            # Save JSON
            safe_name = "".join(x for x in name if x.isalnum() or x in " _-").replace(" ", "_")
            json_filename = f"{safe_name}.json"
            json_filepath = os.path.join(self.sor_db_dir, json_filename)
            
            with open(json_filepath, 'w', encoding='utf-8') as f:
                json.dump(json_structure, f, indent=4)
                
            # Update Registry
            if region not in self.registry:
                self.registry[region] = {"currency": "INR", "sor": []}
                
            new_entry = {
                "state": state,
                "department": department,
                "year": year,
                "name": name,
                "path": f"data/sorDB/{json_filename}"
            }
            self.registry[region]["sor"].append(new_entry)
            
            with open(self.registry_path, 'w', encoding='utf-8') as f:
                json.dump(self.registry, f, indent=4)
                
            self.registry_updated.emit()
            return True, "Excel successfully parsed and uploaded."
        
        except Exception as e:
            return False, f"Error processing Excel file: {e}"