import sys
import os
import json
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget, QTextEdit
from utils.sor_manager import SORManager
from utils.material_db_manager import MaterialDatabaseManager
from widgets.material_input_popup import MaterialInputPopup

def create_sample_data():
    """Creates the folder structure and a dummy JSON file matching the new format to test immediately."""
    os.makedirs("data/sorDB", exist_ok=True)
    registry_path = "data/sor_registry.json"
    
    # 1. Create dummy registry pointing to the new Maha PWD SOR
    if not os.path.exists(registry_path):
        sample_registry = {
            "India": {
                "currency": "INR",
                "sor": [
                    {
                        "state": "Maharashtra",
                        "department": "PWD",
                        "year": 2024,
                        "name": "Maha PWD SOR",
                        "path": "data/sorDB/Maha_PWD_SOR.json"
                    }
                ]
            }
        }
        with open(registry_path, 'w', encoding='utf-8') as f:
            json.dump(sample_registry, f, indent=4)

    # 2. Create the dummy JSON with multiple categories and components
    dummy_sor_path = "data/sorDB/Maha_PWD_SOR.json"
    if not os.path.exists(dummy_sor_path):
        sample_sor = [
            {
                "sheetName": "Foundation",
                "type": "Excavation",
                "data": [
                    {
                        "name": "Soft Rock (Above 6 m)",
                        "quantity": 1,
                        "unit": "cum",
                        "rate": 724.1,
                        "rate_src": "Maha PWD SOR",
                        "carbon_emission": "not_available",
                        "carbon_emission_units": "not_available",
                        "conversion_factor": "not_available",
                        "carbon_emission_src": "not_available",
                        "recycleable": "Non-recyclable"
                    },
                    {
                        "name": "Hard Rock (Blasting) (0 to 1.5m)",
                        "quantity": 1232,
                        "unit": "cum",
                        "rate": 1232,
                        "rate_src": "Maha PWD SOR",
                        "carbon_emission": "not_available",
                        "carbon_emission_units": "not_available",
                        "conversion_factor": "not_available",
                        "carbon_emission_src": "not_available",
                        "recycleable": "Non-recyclable"
                    }
                ]
            },
            {
                "sheetName": "Sub-Structure",
                "type": "Pier",
                "data": [
                    {
                        "name": "Steel Rebar (Fe500)",
                        "quantity": 2,
                        "unit": "MT",
                        "rate": 88341,
                        "rate_src": "Maha PWD SOR",
                        "carbon_emission": 2.6,
                        "carbon_emission_units": "kgCO₂e/kg",
                        "conversion_factor": 1000,
                        "carbon_emission_src": "IFC",
                        "recycleable": "Recyclable"
                    },
                    {
                        "name": "Concreting in Pier(M20) (12.5 to 15m)",
                        "quantity": 3,
                        "unit": "cum",
                        "rate": 9705.6,
                        "rate_src": "Maha PWD SOR",
                        "carbon_emission": 0.11,
                        "carbon_emission_units": "kgCO₂e/kg",
                        "conversion_factor": 2400,
                        "carbon_emission_src": "IFC",
                        "recycleable": "Recyclable"
                    }
                ]
            }
        ]
        with open(dummy_sor_path, 'w', encoding='utf-8') as f:
            json.dump(sample_sor, f, indent=4)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("3psLCCA Search")
        self.resize(600, 500)
        
        # Initialize Backend Managers
        self.sor_manager = SORManager(data_dir="data")
        self.db_manager = MaterialDatabaseManager()

        # UI Layout
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        
        # Updated button text to reflect universal behavior
        btn = QPushButton("Open Material Input Popup")
        btn.setFixedHeight(45)
        btn.setStyleSheet("font-size: 14px; font-weight: bold;")
        btn.clicked.connect(self.open_popup)
        layout.addWidget(btn)
        
        # Output Log area
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet("background-color: #f4f4f4; font-family: monospace;")
        self.log.setPlaceholderText("Submitted JSON data will appear here...")
        layout.addWidget(self.log)


    def open_popup(self):
        # FIX: Removed 'category_name="excavation"' parameter
        popup = MaterialInputPopup(sor_manager=self.sor_manager, db_manager=self.db_manager, parent=self)
        
        # Format the dictionary output nicely into the text box
        def log_data(d):
            import pprint
            formatted_data = pprint.pformat(d, indent=4)
            self.log.append(f"<b>Data Received:</b><br><pre>{formatted_data}</pre><hr>")
            
        popup.data_submitted.connect(log_data)
        popup.exec()


if __name__ == "__main__":
    # Ensure local environment has dummy files mapped before app starts
    create_sample_data() 
    
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())