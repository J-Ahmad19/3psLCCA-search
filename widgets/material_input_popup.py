import os
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, 
                               QLabel, QLineEdit, QComboBox, QPushButton, QCheckBox,
                               QListWidget, QAbstractItemView, QWidget, QFileDialog, 
                               QMessageBox, QScrollArea, QFrame, QSizePolicy, QInputDialog)
from PySide6.QtCore import Qt, QPoint, QEvent, QRect, Signal
from PySide6.QtGui import QDoubleValidator, QCursor
from utils.sor_manager import SORManager
from utils.material_db_manager import MaterialDatabaseManager

DROPDOWN_UNITS = ["cum", "MT", "Rmt", "RMT", "m2", "number"]

class MaterialInputPopup(QDialog):
    data_submitted = Signal(dict)

    def __init__(self, sor_manager: SORManager, db_manager: MaterialDatabaseManager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Material Input Popup")
        self.setMinimumWidth(650)
        self.resize(700, 850)
        
        self.sor_manager = sor_manager
        self.db_manager = db_manager
        
        self.init_ui()
        self.installEventFilter(self)
        self.refresh_sor_dropdowns()

    def init_ui(self):
        # self.setStyleSheet("""
        #     QDialog { background-color: #ffffff; }
        #     QLabel { font-size: 12px; color: #333; font-family: 'Segoe UI', sans-serif; font-weight: 500;}
        #     QLineEdit, QComboBox { 
        #         border: 1px solid #cccccc; border-radius: 6px; padding: 6px 10px; 
        #         background-color: #fcfcfc; font-size: 12px;
        #     }
        #     QLineEdit:focus, QComboBox:focus { border: 1px solid #007BFF; background-color: #ffffff; }
        #     QListWidget { 
        #         border: 1px solid #007BFF; border-radius: 6px; background-color: #ffffff; 
        #         outline: none; font-size: 12px;
        #     }
        #     QListWidget::item { padding: 8px; border-bottom: 1px solid #f0f0f0; }
        #     QListWidget::item:selected { background-color: #e6f3ff; color: #000; font-weight: bold; }
        #     QListWidget::item:hover { background-color: #f5f5f5; }
        #     QScrollArea { border: none; background-color: transparent; }
        # """)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(10)
        
        # --- 1. HEADER (Region & SOR) ---
        header_container = QWidget()
        # header_container.setStyleSheet("background-color: #f8f9fa; border-radius: 8px; padding: 5px;")
        header_layout = QHBoxLayout(header_container)
        
        self.region_combo = QComboBox()
        self.sor_combo = QComboBox()
        self.region_combo.currentTextChanged.connect(self.on_region_changed)
        self.sor_combo.currentTextChanged.connect(self.on_sor_changed)
        
        # upload_btn = QPushButton("📄 Upload Excel SOR")
        # upload_btn.setCursor(QCursor(Qt.PointingHandCursor))
        # upload_btn.setStyleSheet("""
        #     QPushButton { background-color: #28a745; color: white; font-weight: bold; padding: 6px 12px; border-radius: 6px; border: none; }
        #     QPushButton:hover { background-color: #218838; }
        # """)
        # upload_btn.clicked.connect(self.upload_excel_dialog)
        
        header_layout.addWidget(QLabel("Region:"))
        header_layout.addWidget(self.region_combo)
        header_layout.addWidget(QLabel("SOR:"))
        header_layout.addWidget(self.sor_combo, 1) # Give SOR dropdown stretch
        # header_layout.addWidget(upload_btn)
        main_layout.addWidget(header_container)

        # --- 2. SCROLLABLE FORM ---
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_content = QWidget()
        self.form_layout = QFormLayout(self.scroll_content)
        self.form_layout.setSpacing(12)
        self.form_layout.setContentsMargins(5, 10, 15, 10) # Right margin for scrollbar
        
        # Structure Filters
        self.category_combo = QComboBox()
        self.category_combo.currentTextChanged.connect(self.on_category_changed)
        self.form_layout.addRow("Construction Category:", self.category_combo)

        self.component_combo = QComboBox()
        self.form_layout.addRow("Component:", self.component_combo)

        # Library Selection
        self.search_source_combo = QComboBox()
        self.search_source_combo.addItems(["All Sources", "Standard Database (SOR)", "User Personal Libraries"])
        self.search_source_combo.currentTextChanged.connect(self.on_search_source_changed)
        self.form_layout.addRow("Search Source:", self.search_source_combo)

        self.specific_lib_combo = QComboBox()
        self.specific_lib_combo.setVisible(False)
        self.specific_lib_combo.addItem("All User Libraries")
        if self.db_manager:
            for db in self.db_manager.get_available_databases():
                self.specific_lib_combo.addItem(db['name'])
        self.form_layout.addRow("Select Library:", self.specific_lib_combo)

        # Search Bar
        self.material_input = QLineEdit()
        self.material_input.setPlaceholderText("Search material (e.g. 'Steel Rebar')...")
        self.material_input.textEdited.connect(self.update_search_results)
        self.form_layout.addRow("Material Name *", self.material_input)
        
        # Live Suggestions List (Floating Window)
        self.suggestion_list = QListWidget(self)
        self.suggestion_list.setWindowFlags(Qt.SubWindow)
        self.suggestion_list.setFixedHeight(200)
        self.suggestion_list.setFocusPolicy(Qt.NoFocus)
        self.suggestion_list.hide()
        self.suggestion_list.itemClicked.connect(self.on_suggestion_clicked)
        
        self.status_label = QLabel("")
        # self.status_label.setStyleSheet("font-size: 11px;")
        self.form_layout.addRow("", self.status_label)
        
        # Standard Data Fields
        self.quantity_edit = QLineEdit()
        self.quantity_edit.setValidator(QDoubleValidator(0.001, 9999999.99, 3))
        self.form_layout.addRow("Quantity (Unit_A) *", self.quantity_edit)
        
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(DROPDOWN_UNITS)
        self.unit_combo.setEditable(True)
        self.form_layout.addRow("Unit_A *", self.unit_combo)
        
        self.rate_edit = QLineEdit()
        self.form_layout.addRow("Rupees/Unit_A *", self.rate_edit)
        
        self.rate_source_edit = QLineEdit()
        self.form_layout.addRow("Rate source *", self.rate_source_edit)
        
        self.carbon_edit = QLineEdit()
        self.form_layout.addRow("Carbon emission", self.carbon_edit)
        
        self.carbon_unit_edit = QLineEdit()
        self.form_layout.addRow("Carbon emission units", self.carbon_unit_edit)
        
        self.conv_factor_edit = QLineEdit()
        self.form_layout.addRow("Conversion factor (A→B)", self.conv_factor_edit)
        
        self.carbon_source_edit = QLineEdit()
        self.form_layout.addRow("Carbon factor source", self.carbon_source_edit)

        # Recyclable Section
        self.recyclable_check = QCheckBox("Recyclable Material")
        self.recyclable_check.toggled.connect(self.on_recyclable_toggled)
        self.form_layout.addRow("", self.recyclable_check)
        
        self.recyclable_widget = QWidget()
        rec_layout = QFormLayout(self.recyclable_widget)
        rec_layout.setContentsMargins(20, 0, 0, 0)
        self.scrap_rate_edit = QLineEdit()
        self.percentage_qty_edit = QLineEdit()
        rec_layout.addRow("Scrap Rate *", self.scrap_rate_edit)
        rec_layout.addRow("Percentage of Quantities (%) *", self.percentage_qty_edit)
        self.recyclable_widget.setVisible(False)
        self.form_layout.addRow("", self.recyclable_widget)
        
        # Save to DB Section
        self.edit_check = QCheckBox("Edit Database Values")
        self.edit_check.toggled.connect(self.on_edit_toggled)
        self.edit_check.setVisible(False)
        self.form_layout.addRow("", self.edit_check)

        self.db_selection_widget = QWidget()
        db_layout = QHBoxLayout(self.db_selection_widget)
        db_layout.setContentsMargins(0,0,0,0)
        self.save_db_combo = QComboBox()
        self.save_db_combo.addItem("Do not save", None)
        if self.db_manager:
            for db in self.db_manager.get_available_databases():
                self.save_db_combo.addItem(db['name'], db['name'])
            
        new_db_btn = QPushButton("+ New DB")
        new_db_btn.setCursor(QCursor(Qt.PointingHandCursor))
        # new_db_btn.setStyleSheet("background-color: #17a2b8; color: white; font-weight: bold; border-radius: 4px; padding: 4px 8px;")
        new_db_btn.clicked.connect(self.create_new_database)
        db_layout.addWidget(QLabel("Save to Custom Library:"))
        db_layout.addWidget(self.save_db_combo, 1)
        db_layout.addWidget(new_db_btn)
        self.form_layout.addRow("", self.db_selection_widget)

        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)
        
        # --- 3. ACTIONS ---
        self.error_label = QLabel("")
        # self.error_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        main_layout.addWidget(self.error_label)
        
        # Exact requested layout: Add -> Cancel -> Exit
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)
        
        self.add_btn = QPushButton("+ Add Material")
        self.add_btn.setCursor(QCursor(Qt.PointingHandCursor))
        # self.add_btn.setStyleSheet("""
        #     QPushButton { background-color: #007BFF; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: bold; font-size: 13px;}
        #     QPushButton:hover { background-color: #0056b3; }
        # """)
        self.add_btn.clicked.connect(self.submit)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setCursor(QCursor(Qt.PointingHandCursor))
        # self.cancel_btn.setStyleSheet("""
        #     QPushButton { background-color: #f0f0f0; color: #333; border: 1px solid #ccc; padding: 10px 20px; border-radius: 6px; font-weight: bold; font-size: 13px;}
        #     QPushButton:hover { background-color: #e2e2e2; }
        # """)
        self.cancel_btn.clicked.connect(self.reject)

        self.exit_btn = QPushButton("Exit")
        self.exit_btn.setCursor(QCursor(Qt.PointingHandCursor))
        # self.exit_btn.setStyleSheet("""
        #     QPushButton { background-color: #DC3545; color: white; border: none; padding: 10px 20px; border-radius: 6px; font-weight: bold; font-size: 13px;}
        #     QPushButton:hover { background-color: #c82333; }
        # """)
        self.exit_btn.clicked.connect(self.reject)
        
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.exit_btn)
        main_layout.addLayout(btn_layout)

    # --- Suggestion Box Sizing & Positioning ---
    def adjust_list_position(self):
        if hasattr(self, 'material_input') and self.material_input:
            # Map input coordinates to the dialog window
            pos = self.material_input.mapTo(self, QPoint(0, self.material_input.height()))
            
            # Calculate how much space is left horizontally from the input box to the right side of the popup
            available_width = self.width() - pos.x() - 30 
            
            self.suggestion_list.move(pos)
            
            # Ensure the list is AT LEAST as wide as the input box, but can grow to fill the available space
            target_width = max(self.material_input.width(), available_width)
            self.suggestion_list.setFixedWidth(target_width)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.suggestion_list.isVisible():
            self.adjust_list_position()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and self.suggestion_list.isVisible():
            # Hide the suggestion list if the user clicks anywhere outside of it or the input box
            list_rect = QRect(self.suggestion_list.mapToGlobal(QPoint(0,0)), self.suggestion_list.size())
            input_rect = QRect(self.material_input.mapToGlobal(QPoint(0,0)), self.material_input.size())
            if not list_rect.contains(event.globalPosition().toPoint()) and not input_rect.contains(event.globalPosition().toPoint()):
                self.suggestion_list.hide()
        return super().eventFilter(obj, event)

    # --- UI Logic ---
    def refresh_sor_dropdowns(self):
        self.region_combo.blockSignals(True)
        self.region_combo.clear()
        self.region_combo.addItems(self.sor_manager.get_regions())
        self.region_combo.blockSignals(False)
        if self.region_combo.count() > 0:
            self.on_region_changed(self.region_combo.currentText())

    def on_region_changed(self, region):
        self.sor_combo.blockSignals(True)
        self.sor_combo.clear()
        self.sor_combo.addItems(self.sor_manager.get_sors_for_region(region))
        self.sor_combo.blockSignals(False)
        if self.sor_combo.count() > 0:
            self.on_sor_changed(self.sor_combo.currentText())

    def on_sor_changed(self, sor_name):
        if sor_name:
            self.sor_manager.set_active_sor(self.region_combo.currentText(), sor_name)
            self.refresh_structural_dropdowns()

    def refresh_structural_dropdowns(self):
        """Populates Category (Foundation, Sub-Structure) dynamically"""
        self.category_combo.blockSignals(True)
        self.category_combo.clear()
        categories = self.sor_manager.get_categories()
        self.category_combo.addItems(categories)
        self.category_combo.blockSignals(False)
        if categories:
            self.on_category_changed(categories[0])

    def on_category_changed(self, category):
        """Populates Component (Pile, Excavation) based on chosen Category"""
        self.component_combo.clear()
        components = self.sor_manager.get_components_for_category(category)
        self.component_combo.addItems(components)

    # def upload_excel_dialog(self):
    #     file_path, _ = QFileDialog.getOpenFileName(self, "Select SOR Excel File", "", "Excel Files (*.xlsx *.xls)")
    #     if file_path:
    #         name, ok = QInputDialog.getText(self, "SOR Name", "Enter a name for this SOR Database:")
    #         if ok and name:
    #             success, msg = self.sor_manager.upload_sor_from_excel(
    #                 region=self.region_combo.currentText() or "India",
    #                 state="Custom", department="Upload", year=2026, 
    #                 name=name, excel_path=file_path
    #             )
    #             if success:
    #                 QMessageBox.information(self, "Success", msg)
    #                 self.refresh_sor_dropdowns()
    #             else:
    #                 QMessageBox.critical(self, "Error", msg)

    def on_search_source_changed(self, text):
        self.specific_lib_combo.setVisible(text == "User Personal Libraries")
        self.update_search_results(self.material_input.text())

    def update_search_results(self, text):
        if not text:
            self.suggestion_list.hide()
            return

        source = self.search_source_combo.currentText()
        all_results = []
        
        # 1. Search Standard SOR Database
        if source in ["All Sources", "Standard Database (SOR)"]:
            cat = self.category_combo.currentText()
            comp = self.component_combo.currentText()
            results = self.sor_manager.perform_search(cat, comp, text)
            all_results.extend([item.get("name") for item in results])

        # 2. Search User Custom DB
        if source in ["All Sources", "User Personal Libraries"] and self.db_manager:
            user_res = self.db_manager.search_all_databases(text)
            spec_lib = self.specific_lib_combo.currentText()
            if source == "User Personal Libraries" and spec_lib != "All User Libraries":
                user_res = [r for r in user_res if r.get('db_name') == spec_lib]
            all_results.extend([item.get("name") for item in user_res])

        unique_items = sorted(list(set(all_results)))
        self.suggestion_list.clear()
        if unique_items:
            self.suggestion_list.addItems(unique_items)
            self.adjust_list_position() # Calculate dynamic width and correct placement
            self.suggestion_list.show()
            self.suggestion_list.raise_()
        else:
            self.suggestion_list.hide()

    def on_suggestion_clicked(self, item):
        mat_name = item.text()
        self.material_input.setText(mat_name)
        self.suggestion_list.hide()
        
        # Grab specifics from standard DB first, fallback to user DB
        cat = self.category_combo.currentText()
        comp = self.component_combo.currentText()
        details = self.sor_manager.get_detail_by_name(cat, comp, mat_name)
        
        if not details and self.db_manager:
            details = self.db_manager.get_material_details(mat_name)
        
        if details:
            unit = str(details.get("unit", details.get("Unit", "")))
            if self.unit_combo.findText(unit) == -1: self.unit_combo.addItem(unit)
            self.unit_combo.setCurrentText(unit)
            
            self.rate_edit.setText(str(details.get("rate", "")))
            self.rate_source_edit.setText(str(details.get("rate_src", details.get("rate_source", ""))))
            self.carbon_edit.setText(str(details.get("carbon_emission", "")))
            self.carbon_unit_edit.setText(str(details.get("carbon_emission_units", details.get("carbon_unit", ""))))
            self.conv_factor_edit.setText(str(details.get("conversion_factor", "")))
            self.carbon_source_edit.setText(str(details.get("carbon_emission_src", details.get("carbon_source", ""))))
            
            # Check recyclability
            is_rec = str(details.get("recycleable", details.get("recyclable", ""))).lower() == "recyclable"
            self.recyclable_check.setChecked(is_rec)
            
            self.status_label.setText("✅ Material Details Loaded")
            # self.status_label.setStyleSheet("color: green; font-weight: bold;")
            
            # Form lock logic
            self.set_fields_readonly(True)
            self.edit_check.setVisible(True)
            self.edit_check.setChecked(False)
            self.db_selection_widget.setVisible(False)
        else:
            self.status_label.setText("")
            self.set_fields_readonly(False)
            self.edit_check.setVisible(False)
            self.db_selection_widget.setVisible(True)

    def set_fields_readonly(self, readonly):
        self.unit_combo.setEnabled(not readonly)
        for widget in [self.rate_edit, self.rate_source_edit, self.carbon_edit, self.carbon_unit_edit, 
                       self.conv_factor_edit, self.carbon_source_edit, self.scrap_rate_edit, self.percentage_qty_edit]:
            widget.setReadOnly(readonly)
            # Update background color based on readonly state
            # bg_color = "#e9ecef" if readonly else "#ffffff"
            # widget.setStyleSheet(f"border: 1px solid #ced4da; border-radius: 6px; padding: 8px 10px; background-color: {bg_color}; font-size: 12px;")

    def on_edit_toggled(self, checked):
        self.set_fields_readonly(not checked)
        self.db_selection_widget.setVisible(checked)

    def on_recyclable_toggled(self, checked):
        self.recyclable_widget.setVisible(checked)

    def create_new_database(self):
        if not self.db_manager: return
        name, ok = QInputDialog.getText(self, "New Database", "Enter Database Name:")
        if ok and name.strip():
            self.db_manager.create_new_database(name.strip())
            self.save_db_combo.addItem(name.strip(), name.strip())
            self.save_db_combo.setCurrentText(name.strip())

    def submit(self):
        self.error_label.setText("")
        if not self.material_input.text().strip():
            self.error_label.setText("Error: Material Name is required.")
            return
            
        data = {
            "category": self.category_combo.currentText(),  # e.g., "Foundation"
            "component": self.component_combo.currentText(), # e.g., "Excavation"
            "type": self.material_input.text(),             # Material Name
            "quantity": self.quantity_edit.text() or "0",
            "unit": self.unit_combo.currentText(),
            "rate": self.rate_edit.text() or "0.00",
            "rate_data_source": self.rate_source_edit.text(),
            "carbon_emission": self.carbon_edit.text(),
            "carbon_unit": self.carbon_unit_edit.text(),
            "conversion_factor": self.conv_factor_edit.text(),
            "carbon_source": self.carbon_source_edit.text(),
            "recyclable": self.recyclable_check.isChecked(),
            "scrap_rate": self.scrap_rate_edit.text() if self.recyclable_check.isChecked() else "",
            "recycle_percentage": self.percentage_qty_edit.text() if self.recyclable_check.isChecked() else "",
            "target_db": self.save_db_combo.currentData(),
            "save_to_db": True if self.save_db_combo.currentData() else False,
            "is_custom": True 
        }

        # --- THE MISSING LOGIC: ACTUALLY SAVE TO SQLITE ---
        target_database = self.save_db_combo.currentData()
        if target_database and self.db_manager:
            success = self.db_manager.save_material(data, target_database)
            if not success:
                self.error_label.setText("Error: Failed to save to database. Check terminal.")
                return # Stop the popup from closing if DB save fails
        # --------------------------------------------------

        self.data_submitted.emit(data)
        self.accept()