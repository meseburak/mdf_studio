"""
MDF parça fiyatlandırma masaüstü uygulaması (PyQt6).
Veritabanı yok; tüm veriler JSON dosyalarında saklanır (database/*.json).

Özellikler:
- Plaka, kenar bandı, oran seti seçimi (JSON’dan okunur).
- Parça ölçüleri ve bantlanacak kenar adetleri girilir.
- Hesaplama: MDF maliyeti + bant + işçilik + kâr → toplam satış.
- Hesap sonuçları listeye eklenir, CSV/Excel dışa aktarım.
"""

from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from PyQt6 import QtCore, QtGui, QtWidgets
except ImportError as exc:  # pragma: no cover - runtime dependency hint
    raise SystemExit("PyQt6 gerekiyor. Kurulum: pip install pyqt6 pandas openpyxl") from exc


BASE_DIR = Path(__file__).parent
# Yazılabilir veri konumu: HOME/.mdf_studio (env ile değiştirilebilir)
DATA_DIR = Path(os.getenv("MDF_STUDIO_DATA_DIR", Path.home() / ".mdf_studio"))
DEFAULTS_DIR = BASE_DIR / "database"
AUTH_PATH = DATA_DIR / "auth.json"


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def ensure_pin_file() -> None:
    """Create default PIN file if missing."""
    if not AUTH_PATH.exists():
        save_json(AUTH_PATH, {"pin": "1234"})


def load_pin() -> str:
    data = load_json(AUTH_PATH, {})
    pin = data.get("pin", "1234")
    if not isinstance(pin, str):
        pin = str(pin)
    return pin


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        return default


def save_json(path: Path, data: Any) -> None:
    ensure_data_dir()
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def format_currency(value: float) -> str:
    return f"{value:,.2f} TL"


def ceil1(value: float) -> float:
    """Round up to 1 decimal place."""
    return math.ceil(value * 10) / 10


class RotatedLabel(QtWidgets.QLabel):
    """90 derece döndürülmüş dikey metin etiketi."""

    def sizeHint(self) -> QtCore.QSize:  # type: ignore[override]
        s = super().sizeHint()
        return QtCore.QSize(s.height(), s.width())

    def minimumSizeHint(self) -> QtCore.QSize:  # type: ignore[override]
        s = super().minimumSizeHint()
        return QtCore.QSize(s.height(), s.width())

    def paintEvent(self, event: QtGui.QPaintEvent) -> None:  # type: ignore[override]
        painter = QtGui.QPainter(self)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(-90)
        painter.translate(-self.height() / 2, -self.width() / 2)
        opt = QtWidgets.QStyleOption()
        opt.initFrom(self)
        self.style().drawItemText(
            painter,
            QtCore.QRect(0, 0, self.height(), self.width()),
            QtCore.Qt.AlignmentFlag.AlignCenter,
            self.palette(),
            True,
            self.text(),
            self.foregroundRole(),
        )
        painter.end()


def calculate_cost(
    plaka: Dict[str, Any],
    band: Dict[str, Any],
    oran: Dict[str, Any],
    parca_en_mm: int,
    parca_boy_mm: int,
    uzun_adet: int,
    kisa_adet: int,
) -> Dict[str, float]:
    # Plaka m2 fiyatı (plaka_alan = en*boy)
    plaka_alan_m2 = (plaka["en_mm"] * plaka["boy_mm"]) / 1_000_000
    m2_fiyat = plaka["fiyat_tl"] / plaka_alan_m2
    plaka_fire = 1 + float(plaka.get("fire_orani", 0) or 0)

    # Parça alanı * m2 fiyat * plaka fire = MDF maliyeti
    parca_alan_m2 = (parca_en_mm * parca_boy_mm) / 1_000_000
    mdf_maliyet = parca_alan_m2 * m2_fiyat * plaka_fire

    # Kenar bandı: (uzun*boy + kısa*en) → m, fire eklenir, birim fiyatla çarpılır
    bant_m_raw = ((uzun_adet * parca_boy_mm) + (kisa_adet * parca_en_mm)) / 1000
    bant_m_fireli_raw = bant_m_raw * (1 + band.get("fire_orani", 0))
    bant_m = ceil1(bant_m_raw)
    bant_m_fireli = ceil1(bant_m_fireli_raw)
    bant_maliyet = bant_m_fireli * band["birim_fiyat_tl_m"]

    # Temel maliyet + işçilik + kâr
    temel = mdf_maliyet + bant_maliyet
    iscilik = temel * oran.get("iscilik_orani", 0)
    ara_toplam = temel + iscilik
    kar = ara_toplam * oran.get("kar_orani", 0)
    toplam = ara_toplam + kar

    return {
        "mdf_maliyet": round(mdf_maliyet, 2),
        "bant_maliyet": round(bant_maliyet, 2),
        "bant_metraj_m": round(bant_m, 1),
        "bant_metraj_fireli_m": round(bant_m_fireli, 1),
        "iscilik": round(iscilik, 2),
        "kar": round(kar, 2),
        "toplam_satis": round(toplam, 2),
        "parca_alan_m2": round(parca_alan_m2, 4),
    }


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("MDF Studio - Parça Fiyatlandırma")
        self.resize(1400, 800)
        self.status = self.statusBar()  # bilgi mesajları için status bar
        footer = QtWidgets.QLabel("Kullanıcı: Sergen KÜTÜKDEVİREN | Developed by Burak MEŞE")
        footer.setStyleSheet("font-weight:bold;")
        self.status.addPermanentWidget(footer)

        self._ensure_defaults()
        self.plakalar = load_json(DATA_DIR / "plakalar.json", [])
        self.bandlar = load_json(DATA_DIR / "kenar_bandi.json", [])
        self.oranlar = load_json(DATA_DIR / "oran.json", [])
        self.fiyatlar = load_json(DATA_DIR / "fiyat_listesi.json", [])
        # Geçmişi sıfırdan başlat (kalıcı kaydetme yok)
        self.hesaplar: List[Dict[str, Any]] = []

        self._build_ui()
        self._populate_comboboxes()
        self._load_history()

    def _ensure_defaults(self) -> None:
        """Paket içi varsayılan JSON'ları yazılabilir klasöre kopyala (yoksa)."""
        ensure_data_dir()
        for name in ["plakalar.json", "kenar_bandi.json", "oran.json", "auth.json", "fiyat_listesi.json"]:
            target = DATA_DIR / name
            if target.exists():
                continue
            src = DEFAULTS_DIR / name
            if src.exists():
                target.write_bytes(src.read_bytes())
            else:
                # Varsayılan yoksa boş liste/yapı oluştur
                if name == "auth.json":
                    save_json(target, {"pin": "1234"})
                else:
                    save_json(target, [])

    # UI kurulumu
    def _build_ui(self) -> None:
        # Ana iskelet: sol menü + sağ içerik (stack)
        root = QtWidgets.QWidget()
        hbox = QtWidgets.QHBoxLayout(root)
        hbox.setContentsMargins(0, 0, 0, 0)

        # Sol menü
        nav = QtWidgets.QFrame()
        nav.setFixedWidth(220)
        nav.setStyleSheet("background:#1f2c3a; color:white;")
        nav_layout = QtWidgets.QVBoxLayout(nav)
        nav_layout.setContentsMargins(12, 12, 12, 12)
        nav_layout.setSpacing(14)

        self.btn_nav_hesap = QtWidgets.QPushButton("Hesap")
        self.btn_nav_tanim = QtWidgets.QPushButton("Tanımlar")
        self.btn_nav_fiyat = QtWidgets.QPushButton("Fiyat Listesi")
        for btn in [self.btn_nav_hesap, self.btn_nav_tanim, self.btn_nav_fiyat]:
            btn.setCheckable(True)
            btn.setStyleSheet("color:white; text-align:left; padding:10px; font-weight:bold; text-transform: uppercase;")
            nav_layout.addWidget(btn)

        nav_layout.addStretch()

        # Sağ içerik (stacked)
        self.stack = QtWidgets.QStackedWidget()
        self.page_hesap = QtWidgets.QWidget()
        self.page_tanim = QtWidgets.QWidget()
        self.page_fiyat = QtWidgets.QWidget()
        self.stack.addWidget(self.page_hesap)
        self.stack.addWidget(self.page_tanim)
        self.stack.addWidget(self.page_fiyat)

        hbox.addWidget(nav)
        hbox.addWidget(self.stack)
        self.setCentralWidget(root)

        # Hesap sayfası
        layout = QtWidgets.QVBoxLayout(self.page_hesap)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        form = QtWidgets.QGridLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        # Kolon hizaları: etiketler dar, alanlar esneyebilir
        form.setColumnStretch(0, 0)
        form.setColumnStretch(1, 1)
        form.setColumnStretch(2, 0)
        form.setColumnStretch(3, 1)

        row = 0
        self.combo_plaka = QtWidgets.QComboBox()
        self.combo_band = QtWidgets.QComboBox()
        self.combo_oran = QtWidgets.QComboBox()

        # Boy/en sırası değiştirildi; varsayılanlar da yer değiştirdi
        self.spin_boy = QtWidgets.QSpinBox()
        self.spin_boy.setRange(100, 4000)
        self.spin_boy.setValue(1600)
        self.spin_en = QtWidgets.QSpinBox()
        self.spin_en.setRange(100, 4000)
        self.spin_en.setValue(800)
        self.part_name = QtWidgets.QLineEdit()
        self.part_name.setPlaceholderText("Parça adı")
        self.part_name.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Fixed)
        self.spin_adet = QtWidgets.QSpinBox()
        self.spin_adet.setRange(1, 9999)
        self.spin_adet.setValue(1)

        self.spin_uzun = QtWidgets.QSpinBox()
        self.spin_uzun.setRange(0, 20)  # daha fazla kenar adedi için artırıldı
        self.spin_uzun.setValue(2)
        self.spin_kisa = QtWidgets.QSpinBox()
        self.spin_kisa.setRange(0, 20)  # daha fazla kenar adedi için artırıldı
        self.spin_kisa.setValue(1)

        # Parça adı ve adet aynı satırda
        form.addWidget(QtWidgets.QLabel("Parça adı"), row, 0)
        form.addWidget(self.part_name, row, 1)
        form.addWidget(QtWidgets.QLabel("Adet"), row, 2)
        form.addWidget(self.spin_adet, row, 3)
        row += 1

        form.addWidget(QtWidgets.QLabel("Plaka"), row, 0)
        form.addWidget(self.combo_plaka, row, 1)
        form.addWidget(QtWidgets.QLabel("Kenar bandı"), row, 2)
        form.addWidget(self.combo_band, row, 3)
        row += 1

        form.addWidget(QtWidgets.QLabel("Oran seti"), row, 0)
        form.addWidget(self.combo_oran, row, 1)
        row += 1

        form.addWidget(QtWidgets.QLabel("Parça boy (mm)"), row, 0)
        form.addWidget(self.spin_boy, row, 1)
        form.addWidget(QtWidgets.QLabel("Parça en (mm)"), row, 2)
        form.addWidget(self.spin_en, row, 3)
        row += 1

        form.addWidget(QtWidgets.QLabel("Uzun kenar adet"), row, 0)
        form.addWidget(self.spin_uzun, row, 1)
        form.addWidget(QtWidgets.QLabel("Kısa kenar adet"), row, 2)
        form.addWidget(self.spin_kisa, row, 3)
        row += 1

        self.btn_calc = QtWidgets.QPushButton("Hesapla")
        self.btn_calc.setStyleSheet("background:#2d8cff; color:white; padding:8px; font-weight:bold;")
        self.btn_save = QtWidgets.QPushButton("Ekle")
        self.btn_save.setStyleSheet("background:#28a745; color:white; padding:8px; font-weight:bold;")
        form.addWidget(self.btn_calc, row, 0, 1, 2)
        form.addWidget(self.btn_save, row, 2, 1, 2)

        layout.addLayout(form)

        # Sonuç alanı - birim ve genel kutular
        self.lbl_mdf = QtWidgets.QLabel("Birim MDF: -")
        self.lbl_bant = QtWidgets.QLabel("Birim Bant: -")
        self.lbl_bant_metraj = QtWidgets.QLabel("Bant Metraj: -")
        self.lbl_iscilik = QtWidgets.QLabel("Birim İşçilik: -")
        self.lbl_kar = QtWidgets.QLabel("Birim Kâr: -")
        self.lbl_toplam = QtWidgets.QLabel("<b>Birim Toplam: -</b>")
        self.lbl_alan = QtWidgets.QLabel("Alan: - m²")

        self.lbl_mdf_gen = QtWidgets.QLabel("Genel MDF: -")
        self.lbl_bant_gen = QtWidgets.QLabel("Genel Bant: -")
        self.lbl_iscilik_gen = QtWidgets.QLabel("Genel İşçilik: -")
        self.lbl_kar_gen = QtWidgets.QLabel("Genel Kâr: -")
        self.lbl_alan_gen = QtWidgets.QLabel("Genel Alan: - m²")
        self.lbl_bant_metraj_gen = QtWidgets.QLabel("Genel Bant Metraj: -")
        self.lbl_toplam_genel = QtWidgets.QLabel("<b>Genel Toplam: -</b>")

        result_box_birim = QtWidgets.QGroupBox("Birim Hesap Sonucu")
        result_box_birim.setStyleSheet("QGroupBox { font-weight: bold; }")
        birim_layout = QtWidgets.QHBoxLayout(result_box_birim)
        for lbl in [
            self.lbl_mdf,
            self.lbl_bant,
            self.lbl_alan,
            self.lbl_bant_metraj,
            self.lbl_iscilik,
            self.lbl_kar,
            self.lbl_toplam,
        ]:
            lbl.setStyleSheet("font-size:14px;")
            birim_layout.addWidget(lbl)
        birim_layout.addStretch()

        result_box_genel = QtWidgets.QGroupBox("Genel Hesap Sonucu")
        result_box_genel.setStyleSheet("QGroupBox { font-weight: bold; }")
        genel_layout = QtWidgets.QHBoxLayout(result_box_genel)
        for lbl in [
            self.lbl_mdf_gen,
            self.lbl_bant_gen,
            self.lbl_alan_gen,
            self.lbl_bant_metraj_gen,
            self.lbl_iscilik_gen,
            self.lbl_kar_gen,
            self.lbl_toplam_genel,
        ]:
            lbl.setStyleSheet("font-size:14px;")
            genel_layout.addWidget(lbl)
        genel_layout.addStretch()

        layout.addWidget(result_box_birim)
        layout.addWidget(result_box_genel)

        # Geçmiş tablo + sil
        # Geçmiş tablosu
        self.table = QtWidgets.QTableWidget()
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        headers = [
            "Parça",
            "Plaka",
            "Bant",
            "Oran",
            "Boy",
            "En",
            "Uzn",
            "Kısa",
            "Adet",
            "Genel Bant Metraj (m)",
            "Genel Alan (m²)",
            "Genel Toplam",
        ]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Interactive)
        header.setDefaultSectionSize(130)
        header.setMinimumSectionSize(100)
        header.setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table)

        hist_actions = QtWidgets.QHBoxLayout()
        self.btn_edit_hist = QtWidgets.QPushButton("Seçiliyi düzenle")
        self.btn_delete_hist = QtWidgets.QPushButton("Seçili kaydı sil")
        self.btn_excel = QtWidgets.QPushButton("Excel / Detay")
        self.btn_excel_genel = QtWidgets.QPushButton("Excel / Genel")
        hist_actions.addWidget(self.btn_edit_hist)
        hist_actions.addWidget(self.btn_delete_hist)
        hist_actions.addStretch()
        hist_actions.addWidget(self.btn_excel)
        hist_actions.addWidget(self.btn_excel_genel)
        layout.addLayout(hist_actions)

        # Toplam özet alanı (geçici hesaplar için)
        self.lbl_history_total = QtWidgets.QLabel("Toplam: -")
        self.lbl_history_total.setStyleSheet("font-weight:bold;")
        layout.addWidget(self.lbl_history_total)

        # Tanımlar sayfası
        tanim_layout = QtWidgets.QVBoxLayout(self.page_tanim)
        tanim_layout.setContentsMargins(12, 12, 12, 12)
        self.tab_tanim = QtWidgets.QTabWidget()  # plaka/bant/oran tanım sekmeleri
        tanim_layout.addWidget(self.tab_tanim)
        self._build_tanim_tabs()

        # Fiyat listesi sayfası
        fiyat_layout = QtWidgets.QVBoxLayout(self.page_fiyat)
        fiyat_layout.setContentsMargins(12, 12, 12, 12)
        self.table_fiyat = QtWidgets.QTableWidget()
        self.table_fiyat.setColumnCount(4)
        self.table_fiyat.setHorizontalHeaderLabels(["id", "Açıklama", "Malzeme", "Fiyat"])
        self.table_fiyat.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table_fiyat.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_fiyat.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        fiyat_layout.addWidget(self.table_fiyat)

        gb4 = QtWidgets.QGroupBox("Fiyat listesi ekle / sil")
        gb4.setStyleSheet(
            "QGroupBox { font-weight: bold; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; }"
        )
        form4 = QtWidgets.QHBoxLayout(gb4)
        self.f_aciklama = QtWidgets.QLineEdit()
        self.f_aciklama.setPlaceholderText("Açıklama")
        self.f_malzeme = QtWidgets.QLineEdit()
        self.f_malzeme.setPlaceholderText("Malzeme")
        self.f_fiyat = QtWidgets.QDoubleSpinBox(); self.f_fiyat.setRange(0, 1_000_000); self.f_fiyat.setDecimals(2)
        form4.addWidget(QtWidgets.QLabel("Açıklama")); form4.addWidget(self.f_aciklama)
        form4.addWidget(QtWidgets.QLabel("Malzeme")); form4.addWidget(self.f_malzeme)
        form4.addWidget(QtWidgets.QLabel("Fiyat TL")); form4.addWidget(self.f_fiyat)
        self.btn_add_fiyat = QtWidgets.QPushButton("Ekle")
        self.btn_add_fiyat.setStyleSheet("background:#28a745; color:white; padding:6px 10px; font-weight:bold;")
        self.btn_del_fiyat = QtWidgets.QPushButton("Seçiliyi sil")
        self.btn_del_fiyat.setStyleSheet("background:#e55353; color:white; padding:6px 10px; font-weight:bold;")
        form4.addWidget(self.btn_add_fiyat); form4.addWidget(self.btn_del_fiyat)
        fiyat_layout.addWidget(gb4)

        self.btn_add_fiyat.clicked.connect(self.add_fiyat)
        self.btn_del_fiyat.clicked.connect(self.del_fiyat)
        self.table_fiyat.itemSelectionChanged.connect(self._on_select_fiyat)

        # events
        self.btn_calc.clicked.connect(self.calculate)
        self.btn_save.clicked.connect(self.save_result)
        self.btn_excel.clicked.connect(self.export_excel)
        self.btn_excel_genel.clicked.connect(self.export_excel_general)
        self.btn_edit_hist.clicked.connect(self.edit_history_item)
        self.btn_delete_hist.clicked.connect(self.delete_history_item)
        self.btn_nav_hesap.clicked.connect(lambda: self._switch_page(0))
        self.btn_nav_tanim.clicked.connect(lambda: self._switch_page(1))
        self.btn_nav_fiyat.clicked.connect(lambda: self._switch_page(2))
        self._switch_page(0)

        # Girdi değişince yeniden hesap zorunluluğu için işaretle
        for widget in [
            self.combo_plaka,
            self.combo_band,
            self.combo_oran,
            self.spin_boy,
            self.spin_en,
            self.spin_uzun,
            self.spin_kisa,
            self.part_name,
        ]:
            if isinstance(widget, QtWidgets.QLineEdit):
                widget.textChanged.connect(self._mark_dirty)
            elif isinstance(widget, QtWidgets.QSpinBox):
                widget.valueChanged.connect(self._mark_dirty)
            elif isinstance(widget, QtWidgets.QComboBox):
                widget.currentIndexChanged.connect(self._mark_dirty)

        self.btn_nav_hesap.clicked.connect(lambda: self._switch_page(0))
        self.btn_nav_tanim.clicked.connect(lambda: self._switch_page(1))
        self._switch_page(0)

        self._last_result: Optional[Dict[str, float]] = None
        self._edit_index: Optional[int] = None
        self._edit_plaka_index: Optional[int] = None
        self._edit_band_index: Optional[int] = None
        self._edit_oran_index: Optional[int] = None
        self._edit_fiyat_index: Optional[int] = None

    def notify(self, message: str) -> None:
        """Show a short status message without blocking the user."""
        if self.status:
            self.status.showMessage(message, 3000)

    def _mark_dirty(self) -> None:
        """Girdi değişti; yeniden hesaplama gereksin."""
        self._last_result = None
        self.lbl_mdf.setText("Birim MDF: -")
        self.lbl_bant.setText("Birim Bant: -")
        self.lbl_bant_metraj.setText("Bant Metraj: -")
        self.lbl_iscilik.setText("Birim İşçilik: -")
        self.lbl_kar.setText("Birim Kâr: -")
        self.lbl_toplam.setText("<b>Birim Toplam: -</b>")
        self.lbl_alan.setText("Alan: - m²")
        self.lbl_mdf_gen.setText("Genel MDF: -")
        self.lbl_bant_gen.setText("Genel Bant: -")
        self.lbl_bant_metraj_gen.setText("Genel Bant Metraj: -")
        self.lbl_iscilik_gen.setText("Genel İşçilik: -")
        self.lbl_kar_gen.setText("Genel Kâr: -")
        self.lbl_toplam_genel.setText("<b>Genel Toplam: -</b>")
        self.lbl_alan_gen.setText("Genel Alan: - m²")
        if self._edit_index is None:
            self.btn_save.setText("Ekle")

    def confirm_delete(self, message: str) -> bool:
        """Ask user before delete operations."""
        res = QtWidgets.QMessageBox.question(
            self,
            "Silme onayı",
            message,
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
        )
        return res == QtWidgets.QMessageBox.StandardButton.Yes

    def _build_tanim_tabs(self) -> None:
        # Plaka
        plaka_widget = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(plaka_widget)
        self.table_plaka = QtWidgets.QTableWidget()
        self.table_plaka.setColumnCount(7)
        self.table_plaka.setHorizontalHeaderLabels(["id", "Ad", "Kalınlık", "En", "Boy", "Fiyat", "Fire"])
        self.table_plaka.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table_plaka.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_plaka.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        v.addWidget(self.table_plaka)

        gb = QtWidgets.QGroupBox("Plaka ekle / sil")
        gb.setStyleSheet(
            "QGroupBox { font-weight: bold; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; }"
        )
        form = QtWidgets.QHBoxLayout(gb)
        self.p_ad = QtWidgets.QLineEdit()
        self.p_ad.setPlaceholderText("Plaka adı")
        self.p_kalinlik = QtWidgets.QSpinBox(); self.p_kalinlik.setRange(1, 80); self.p_kalinlik.setValue(18)
        self.p_en = QtWidgets.QSpinBox(); self.p_en.setRange(100, 5000); self.p_en.setValue(2800)
        self.p_boy = QtWidgets.QSpinBox(); self.p_boy.setRange(100, 5000); self.p_boy.setValue(2100)
        self.p_fiyat = QtWidgets.QDoubleSpinBox(); self.p_fiyat.setRange(0, 1_000_000); self.p_fiyat.setDecimals(2); self.p_fiyat.setValue(1885)
        self.p_fire = QtWidgets.QDoubleSpinBox(); self.p_fire.setRange(0, 1); self.p_fire.setDecimals(3); self.p_fire.setSingleStep(0.01); self.p_fire.setValue(0.0)
        form.addWidget(QtWidgets.QLabel("Ad")); form.addWidget(self.p_ad)
        form.addWidget(QtWidgets.QLabel("Kalınlık")); form.addWidget(self.p_kalinlik)
        form.addWidget(QtWidgets.QLabel("En")); form.addWidget(self.p_en)
        form.addWidget(QtWidgets.QLabel("Boy")); form.addWidget(self.p_boy)
        form.addWidget(QtWidgets.QLabel("Fiyat TL")); form.addWidget(self.p_fiyat)
        form.addWidget(QtWidgets.QLabel("Fire (0-1)")); form.addWidget(self.p_fire)
        self.btn_add_plaka = QtWidgets.QPushButton("Ekle")
        self.btn_add_plaka.setStyleSheet("background:#28a745; color:white; padding:6px 10px; font-weight:bold;")
        self.btn_del_plaka = QtWidgets.QPushButton("Seçiliyi sil")
        self.btn_del_plaka.setStyleSheet("background:#e55353; color:white; padding:6px 10px; font-weight:bold;")
        form.addWidget(self.btn_add_plaka); form.addWidget(self.btn_del_plaka)
        v.addWidget(gb)

        self.btn_add_plaka.clicked.connect(self.add_plaka)  # JSON’a plaka ekle
        self.btn_del_plaka.clicked.connect(self.del_plaka)  # plaka sil
        self.table_plaka.itemSelectionChanged.connect(self._on_select_plaka)

        # Kenar bandı
        band_widget = QtWidgets.QWidget()
        v2 = QtWidgets.QVBoxLayout(band_widget)
        self.table_band = QtWidgets.QTableWidget()
        self.table_band.setColumnCount(4)
        self.table_band.setHorizontalHeaderLabels(["id", "Ad", "TL/m", "Fire"])
        self.table_band.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table_band.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_band.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        v2.addWidget(self.table_band)

        gb2 = QtWidgets.QGroupBox("Kenar bandı ekle / sil")
        gb2.setStyleSheet(
            "QGroupBox { font-weight: bold; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; }"
        )
        form2 = QtWidgets.QHBoxLayout(gb2)
        self.b_ad = QtWidgets.QLineEdit("Standart")
        self.b_fiyat = QtWidgets.QDoubleSpinBox(); self.b_fiyat.setRange(0, 1_000_000); self.b_fiyat.setDecimals(2); self.b_fiyat.setValue(5.7)
        self.b_fire = QtWidgets.QDoubleSpinBox(); self.b_fire.setRange(0, 1); self.b_fire.setDecimals(2); self.b_fire.setSingleStep(0.01); self.b_fire.setValue(0.05)
        form2.addWidget(QtWidgets.QLabel("Ad")); form2.addWidget(self.b_ad)
        form2.addWidget(QtWidgets.QLabel("TL/m")); form2.addWidget(self.b_fiyat)
        form2.addWidget(QtWidgets.QLabel("Fire")); form2.addWidget(self.b_fire)
        self.btn_add_band = QtWidgets.QPushButton("Ekle")
        self.btn_add_band.setStyleSheet("background:#28a745; color:white; padding:6px 10px; font-weight:bold;")
        self.btn_del_band = QtWidgets.QPushButton("Seçiliyi sil")
        self.btn_del_band.setStyleSheet("background:#e55353; color:white; padding:6px 10px; font-weight:bold;")
        form2.addWidget(self.btn_add_band); form2.addWidget(self.btn_del_band)
        v2.addWidget(gb2)

        self.btn_add_band.clicked.connect(self.add_band)  # JSON’a bant ekle
        self.btn_del_band.clicked.connect(self.del_band)  # bant sil
        self.table_band.itemSelectionChanged.connect(self._on_select_band)

        # Oran
        oran_widget = QtWidgets.QWidget()
        v3 = QtWidgets.QVBoxLayout(oran_widget)
        self.table_oran = QtWidgets.QTableWidget()
        self.table_oran.setColumnCount(4)
        self.table_oran.setHorizontalHeaderLabels(["id", "Ad", "İşçilik", "Kâr"])
        self.table_oran.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.table_oran.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table_oran.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        v3.addWidget(self.table_oran)

        gb3 = QtWidgets.QGroupBox("Oran seti ekle / sil")
        gb3.setStyleSheet(
            "QGroupBox { font-weight: bold; border: 1px solid #d0d7de; border-radius: 6px; padding: 8px; }"
        )
        form3 = QtWidgets.QHBoxLayout(gb3)
        self.o_ad = QtWidgets.QLineEdit("Varsayılan")
        self.o_iscilik = QtWidgets.QDoubleSpinBox(); self.o_iscilik.setRange(0, 5); self.o_iscilik.setDecimals(2); self.o_iscilik.setSingleStep(0.05); self.o_iscilik.setValue(0.20)
        self.o_kar = QtWidgets.QDoubleSpinBox(); self.o_kar.setRange(0, 5); self.o_kar.setDecimals(2); self.o_kar.setSingleStep(0.05); self.o_kar.setValue(0.30)
        form3.addWidget(QtWidgets.QLabel("Ad")); form3.addWidget(self.o_ad)
        form3.addWidget(QtWidgets.QLabel("İşçilik")); form3.addWidget(self.o_iscilik)
        form3.addWidget(QtWidgets.QLabel("Kâr")); form3.addWidget(self.o_kar)
        self.btn_add_oran = QtWidgets.QPushButton("Ekle")
        self.btn_add_oran.setStyleSheet("background:#28a745; color:white; padding:6px 10px; font-weight:bold;")
        self.btn_del_oran = QtWidgets.QPushButton("Seçiliyi sil")
        self.btn_del_oran.setStyleSheet("background:#e55353; color:white; padding:6px 10px; font-weight:bold;")
        form3.addWidget(self.btn_add_oran); form3.addWidget(self.btn_del_oran)
        v3.addWidget(gb3)

        self.btn_add_oran.clicked.connect(self.add_oran)  # oran ekle
        self.btn_del_oran.clicked.connect(self.del_oran)  # oran sil
        self.table_oran.itemSelectionChanged.connect(self._on_select_oran)

        self.tab_tanim.addTab(plaka_widget, "Plaka")
        self.tab_tanim.addTab(band_widget, "Kenar Bandı")
        self.tab_tanim.addTab(oran_widget, "Oran")
    def _switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        self.btn_nav_hesap.setChecked(index == 0)
        self.btn_nav_tanim.setChecked(index == 1)
        self.btn_nav_fiyat.setChecked(index == 2)

    def _populate_comboboxes(self) -> None:
        self.combo_plaka.clear()
        for p in self.plakalar:
            label = self._label_plaka(p)
            text = f"{label} - {p.get('fiyat_tl', '')} TL"
            self.combo_plaka.addItem(text, p["id"])

        self.combo_band.clear()
        for b in self.bandlar:
            text = f"{b['ad']} ({b['birim_fiyat_tl_m']} TL/m, fire %{int(b['fire_orani']*100)})"
            self.combo_band.addItem(text, b["id"])

        self.combo_oran.clear()
        for o in self.oranlar:
            text = f"{o['ad']} (işçilik %{int(o['iscilik_orani']*100)}, kâr %{int(o['kar_orani']*100)})"
            self.combo_oran.addItem(text, o["id"])
        self._refresh_tanim_tables()

    def _find_by_id(self, data: List[Dict[str, Any]], id_val: Any) -> Optional[Dict[str, Any]]:
        for item in data:
            if item.get("id") == id_val:
                return item
        return None

    def calculate(self) -> None:
        plaka_id = self.combo_plaka.currentData()
        band_id = self.combo_band.currentData()
        oran_id = self.combo_oran.currentData()
        plaka = self._find_by_id(self.plakalar, plaka_id)
        band = self._find_by_id(self.bandlar, band_id)
        oran = self._find_by_id(self.oranlar, oran_id)
        if not (plaka and band and oran):
            QtWidgets.QMessageBox.warning(self, "Eksik", "Plaka, bant ve oran seçiniz.")
            return

        en = int(self.spin_en.value())
        boy = int(self.spin_boy.value())
        uzun = int(self.spin_uzun.value())
        kisa = int(self.spin_kisa.value())

        result = calculate_cost(plaka, band, oran, en, boy, uzun, kisa)  # hesaplama motoru
        self._last_result = result

        adet = int(self.spin_adet.value())
        genel_mdf = result["mdf_maliyet"] * adet
        genel_bant = result["bant_maliyet"] * adet
        genel_bant_metraj = ceil1(result["bant_metraj_m"] * adet)
        genel_bant_metraj_fireli = ceil1(result["bant_metraj_fireli_m"] * adet)
        genel_isc = result["iscilik"] * adet
        genel_alan = result["parca_alan_m2"] * adet
        genel_kar = result["kar"] * adet
        genel_toplam = result["toplam_satis"] * adet

        self.lbl_alan.setText(f"Alan: {result['parca_alan_m2']} m²")
        self.lbl_mdf.setText(f"Birim MDF: {format_currency(result['mdf_maliyet'])}")
        self.lbl_bant.setText(f"Birim Bant: {format_currency(result['bant_maliyet'])}")
        self.lbl_bant_metraj.setText(f"Bant Metraj (fireli): {result['bant_metraj_fireli_m']} m")
        self.lbl_iscilik.setText(f"Birim İşçilik: {format_currency(result['iscilik'])}")
        self.lbl_kar.setText(f"Birim Kâr: {format_currency(result['kar'])}")
        self.lbl_toplam.setText(f"<b>Birim Toplam: {format_currency(result['toplam_satis'])}</b>")

        self.lbl_mdf_gen.setText(f"Genel MDF: {format_currency(genel_mdf)}")
        self.lbl_bant_gen.setText(f"Genel Bant: {format_currency(genel_bant)}")
        self.lbl_bant_metraj_gen.setText(f"Genel Bant Metraj (fireli): {genel_bant_metraj_fireli} m")
        self.lbl_iscilik_gen.setText(f"Genel İşçilik: {format_currency(genel_isc)}")
        self.lbl_kar_gen.setText(f"Genel Kâr: {format_currency(genel_kar)}")
        self.lbl_toplam_genel.setText(f"<b>Genel Toplam ({adet} adet): {format_currency(genel_toplam)}</b>")
        self.lbl_alan_gen.setText(f"Genel Alan: {genel_alan} m²")
        self.notify("Hesaplandı.")

    def save_result(self) -> None:
        if not self._last_result:
            QtWidgets.QMessageBox.information(self, "Bilgi", "Önce hesaplayın.")
            return
        plaka_id = self.combo_plaka.currentData()
        band_id = self.combo_band.currentData()
        oran_id = self.combo_oran.currentData()

        entry = {
            "id": len(self.hesaplar) + 1,
            "parca_ad": self.part_name.text().strip(),
            "plaka_id": plaka_id,
            "band_id": band_id,
            "oran_id": oran_id,
            "parca_en_mm": int(self.spin_en.value()),
            "parca_boy_mm": int(self.spin_boy.value()),
            "uzun_adet": int(self.spin_uzun.value()),
            "kisa_adet": int(self.spin_kisa.value()),
            "adet": int(self.spin_adet.value()),
            **self._last_result,
        }
        entry["genel_alan_m2"] = entry["adet"] * entry.get("parca_alan_m2", 0)
        entry["genel_mdf"] = entry["adet"] * entry["mdf_maliyet"]
        entry["genel_bant"] = entry["adet"] * entry["bant_maliyet"]
        entry["genel_bant_metraj"] = ceil1(entry["adet"] * entry["bant_metraj_m"])
        entry["genel_bant_metraj_fireli"] = ceil1(entry["adet"] * entry["bant_metraj_fireli_m"])
        entry["genel_iscilik"] = entry["adet"] * entry["iscilik"]
        entry["genel_kar"] = entry["adet"] * entry["kar"]
        entry["genel_toplam"] = entry["adet"] * entry["toplam_satis"]
        if self._edit_index is not None and 0 <= self._edit_index < len(self.hesaplar):
            entry["id"] = self.hesaplar[self._edit_index].get("id", entry["id"])
            self.hesaplar[self._edit_index] = entry
            self._edit_index = None
            self.btn_save.setText("Ekle")
        else:
            self.hesaplar.append(entry)
        self._load_history()
        self.notify("Kaydedildi.")

    def _load_history(self) -> None:
        self.table.setRowCount(len(self.hesaplar))
        toplam = 0.0
        for row, item in enumerate(self.hesaplar):
            plaka = self._find_by_id(self.plakalar, item.get("plaka_id"))
            band = self._find_by_id(self.bandlar, item.get("band_id"))
            oran = self._find_by_id(self.oranlar, item.get("oran_id"))

            self.table.setItem(row, 0, QtWidgets.QTableWidgetItem(item.get("parca_ad", "")))
            self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(self._label_plaka(plaka)))
            self.table.setItem(row, 2, QtWidgets.QTableWidgetItem(self._label_band(band)))
            self.table.setItem(row, 3, QtWidgets.QTableWidgetItem(self._label_oran(oran)))
            self.table.setItem(row, 4, QtWidgets.QTableWidgetItem(str(item.get("parca_boy_mm", ""))))
            self.table.setItem(row, 5, QtWidgets.QTableWidgetItem(str(item.get("parca_en_mm", ""))))
            self.table.setItem(row, 6, QtWidgets.QTableWidgetItem(str(item.get("uzun_adet", ""))))
            self.table.setItem(row, 7, QtWidgets.QTableWidgetItem(str(item.get("kisa_adet", ""))))
            adet = int(item.get("adet", 1) or 1)
            self.table.setItem(row, 8, QtWidgets.QTableWidgetItem(str(adet)))
            genel_bant_metraj = item.get("genel_bant_metraj_fireli") or item.get("genel_bant_metraj", "")
            self.table.setItem(row, 9, QtWidgets.QTableWidgetItem(str(genel_bant_metraj)))
            self.table.setItem(row, 10, QtWidgets.QTableWidgetItem(str(item.get("genel_alan_m2", ""))))
            genel_toplam = float(item.get("genel_toplam", 0) or 0)
            toplam += genel_toplam
            self.table.setItem(row, 11, QtWidgets.QTableWidgetItem(format_currency(genel_toplam)))

        # Alt toplam etiketi
        self.lbl_history_total.setText(f"Toplam: {format_currency(toplam)}  |  Kayıt: {len(self.hesaplar)}")

    def delete_history_item(self) -> None:
        selection = self.table.selectionModel().selectedRows()
        if not selection:
            QtWidgets.QMessageBox.information(self, "Bilgi", "Satır seçiniz.")
            return
        if not self.confirm_delete("Seçili hesap kaydını silmek istiyor musunuz?"):
            return
        rows = sorted([idx.row() for idx in selection], reverse=True)
        for r in rows:
            if 0 <= r < len(self.hesaplar):
                del self.hesaplar[r]
        self._load_history()
        self.notify("Kayıt silindi.")

    def _refresh_tanim_tables(self) -> None:
        # Plaka tablosu
        self.table_plaka.setRowCount(len(self.plakalar))
        for r, p in enumerate(self.plakalar):
            self.table_plaka.setItem(r, 0, QtWidgets.QTableWidgetItem(str(p.get("id", ""))))
            self.table_plaka.setItem(r, 1, QtWidgets.QTableWidgetItem(str(p.get("ad", ""))))
            self.table_plaka.setItem(r, 2, QtWidgets.QTableWidgetItem(str(p.get("kalinlik_mm", ""))))
            self.table_plaka.setItem(r, 3, QtWidgets.QTableWidgetItem(str(p.get("en_mm", ""))))
            self.table_plaka.setItem(r, 4, QtWidgets.QTableWidgetItem(str(p.get("boy_mm", ""))))
            self.table_plaka.setItem(r, 5, QtWidgets.QTableWidgetItem(str(p.get("fiyat_tl", ""))))
            self.table_plaka.setItem(r, 6, QtWidgets.QTableWidgetItem(str(p.get("fire_orani", ""))))

        # Band tablosu
        self.table_band.setRowCount(len(self.bandlar))
        for r, b in enumerate(self.bandlar):
            self.table_band.setItem(r, 0, QtWidgets.QTableWidgetItem(str(b["id"])))
            self.table_band.setItem(r, 1, QtWidgets.QTableWidgetItem(b["ad"]))
            self.table_band.setItem(r, 2, QtWidgets.QTableWidgetItem(str(b["birim_fiyat_tl_m"])))
            self.table_band.setItem(r, 3, QtWidgets.QTableWidgetItem(str(b["fire_orani"])))

        # Oran tablosu
        self.table_oran.setRowCount(len(self.oranlar))
        for r, o in enumerate(self.oranlar):
            self.table_oran.setItem(r, 0, QtWidgets.QTableWidgetItem(str(o["id"])))
            self.table_oran.setItem(r, 1, QtWidgets.QTableWidgetItem(o["ad"]))
            self.table_oran.setItem(r, 2, QtWidgets.QTableWidgetItem(str(o["iscilik_orani"])))
            self.table_oran.setItem(r, 3, QtWidgets.QTableWidgetItem(str(o["kar_orani"])))

        # Fiyat listesi tablosu
        self.table_fiyat.setRowCount(len(self.fiyatlar))
        for r, f in enumerate(self.fiyatlar):
            self.table_fiyat.setItem(r, 0, QtWidgets.QTableWidgetItem(str(f.get("id", ""))))
            self.table_fiyat.setItem(r, 1, QtWidgets.QTableWidgetItem(str(f.get("aciklama", ""))))
            self.table_fiyat.setItem(r, 2, QtWidgets.QTableWidgetItem(str(f.get("malzeme", ""))))
            self.table_fiyat.setItem(r, 3, QtWidgets.QTableWidgetItem(str(f.get("fiyat_tl", ""))))

    def _next_id(self, items: List[Dict[str, Any]]) -> int:
        if not items:
            return 1
        return max(int(i.get("id", 0)) for i in items) + 1

    def add_plaka(self) -> None:
        ad = self.p_ad.text().strip()
        new = {
            "id": self._next_id(self.plakalar),
            "ad": ad or None,
            "kalinlik_mm": int(self.p_kalinlik.value()),
            "en_mm": int(self.p_en.value()),
            "boy_mm": int(self.p_boy.value()),
            "fiyat_tl": float(self.p_fiyat.value()),
            "fire_orani": float(self.p_fire.value()),
        }
        if self._edit_plaka_index is not None and 0 <= self._edit_plaka_index < len(self.plakalar):
            new["id"] = self.plakalar[self._edit_plaka_index].get("id", new["id"])
            self.plakalar[self._edit_plaka_index] = new
            self._edit_plaka_index = None
            self.btn_add_plaka.setText("Ekle")
        else:
            self.plakalar.append(new)
        save_json(DATA_DIR / "plakalar.json", self.plakalar)
        self._populate_comboboxes()
        self.notify("Plaka eklendi.")

    def del_plaka(self) -> None:
        row = self.table_plaka.currentRow()
        if row < 0 or row >= len(self.plakalar):
            return
        if not self.confirm_delete("Seçili plakayı silmek istiyor musunuz?"):
            return
        del self.plakalar[row]
        save_json(DATA_DIR / "plakalar.json", self.plakalar)
        self._populate_comboboxes()
        self._edit_plaka_index = None
        self.btn_add_plaka.setText("Ekle")
        self.notify("Plaka silindi.")

    def add_band(self) -> None:
        new = {
            "id": self._next_id(self.bandlar),
            "ad": self.b_ad.text() or "Bant",
            "birim_fiyat_tl_m": float(self.b_fiyat.value()),
            "fire_orani": float(self.b_fire.value()),
        }
        if self._edit_band_index is not None and 0 <= self._edit_band_index < len(self.bandlar):
            new["id"] = self.bandlar[self._edit_band_index].get("id", new["id"])
            self.bandlar[self._edit_band_index] = new
            self._edit_band_index = None
            self.btn_add_band.setText("Ekle")
        else:
            self.bandlar.append(new)
        save_json(DATA_DIR / "kenar_bandi.json", self.bandlar)
        self._populate_comboboxes()
        self.notify("Kenar bandı eklendi.")

    def del_band(self) -> None:
        row = self.table_band.currentRow()
        if row < 0 or row >= len(self.bandlar):
            return
        if not self.confirm_delete("Seçili kenar bandını silmek istiyor musunuz?"):
            return
        del self.bandlar[row]
        save_json(DATA_DIR / "kenar_bandi.json", self.bandlar)
        self._populate_comboboxes()
        self._edit_band_index = None
        self.btn_add_band.setText("Ekle")
        self.notify("Kenar bandı silindi.")

    def add_oran(self) -> None:
        new = {
            "id": self._next_id(self.oranlar),
            "ad": self.o_ad.text() or "Oran",
            "iscilik_orani": float(self.o_iscilik.value()),
            "kar_orani": float(self.o_kar.value()),
        }
        if self._edit_oran_index is not None and 0 <= self._edit_oran_index < len(self.oranlar):
            new["id"] = self.oranlar[self._edit_oran_index].get("id", new["id"])
            self.oranlar[self._edit_oran_index] = new
            self._edit_oran_index = None
            self.btn_add_oran.setText("Ekle")
        else:
            self.oranlar.append(new)
        save_json(DATA_DIR / "oran.json", self.oranlar)
        self._populate_comboboxes()
        self.notify("Oran seti eklendi.")

    def del_oran(self) -> None:
        row = self.table_oran.currentRow()
        if row < 0 or row >= len(self.oranlar):
            return
        if not self.confirm_delete("Seçili oran setini silmek istiyor musunuz?"):
            return
        del self.oranlar[row]
        save_json(DATA_DIR / "oran.json", self.oranlar)
        self._populate_comboboxes()
        self._edit_oran_index = None
        self.btn_add_oran.setText("Ekle")
        self.notify("Oran seti silindi.")

    def add_fiyat(self) -> None:
        new = {
            "id": self._next_id(self.fiyatlar),
            "aciklama": self.f_aciklama.text().strip(),
            "malzeme": self.f_malzeme.text().strip(),
            "fiyat_tl": float(self.f_fiyat.value()),
        }
        if self._edit_fiyat_index is not None and 0 <= self._edit_fiyat_index < len(self.fiyatlar):
            new["id"] = self.fiyatlar[self._edit_fiyat_index].get("id", new["id"])
            self.fiyatlar[self._edit_fiyat_index] = new
            self._edit_fiyat_index = None
            self.btn_add_fiyat.setText("Ekle")
        else:
            self.fiyatlar.append(new)
        save_json(DATA_DIR / "fiyat_listesi.json", self.fiyatlar)
        self._refresh_tanim_tables()
        self.notify("Fiyat listesi kaydedildi.")

    def del_fiyat(self) -> None:
        row = self.table_fiyat.currentRow()
        if row < 0 or row >= len(self.fiyatlar):
            return
        if not self.confirm_delete("Seçili fiyat kaydını silmek istiyor musunuz?"):
            return
        del self.fiyatlar[row]
        save_json(DATA_DIR / "fiyat_listesi.json", self.fiyatlar)
        self._refresh_tanim_tables()
        self._edit_fiyat_index = None
        self.btn_add_fiyat.setText("Ekle")
        self.notify("Fiyat kaydı silindi.")

    def _label_plaka(self, p: Optional[Dict[str, Any]]) -> str:
        if not p:
            return "-"
        ad = p.get("ad")
        base = f"{p.get('kalinlik_mm', '')}mm {p.get('en_mm', '')}x{p.get('boy_mm', '')}"
        fire = p.get("fire_orani")
        suffix = f" fire %{int(fire*100)}" if isinstance(fire, (int, float)) else ""
        return f"{ad} ({base}{suffix})" if ad else f"{base}{suffix}"

    def _label_band(self, b: Optional[Dict[str, Any]]) -> str:
        if not b:
            return "-"
        return f"{b['ad']} ({b['birim_fiyat_tl_m']} TL/m)"

    def _label_oran(self, o: Optional[Dict[str, Any]]) -> str:
        if not o:
            return "-"
        return f"{o['ad']} (i%{int(o['iscilik_orani']*100)}, k%{int(o['kar_orani']*100)})"

    def _set_combo_by_id(self, combo: QtWidgets.QComboBox, id_val: Any) -> None:
        """Combobox içinden data() ile eşleşen id'yi seç."""
        for i in range(combo.count()):
            if combo.itemData(i) == id_val:
                combo.setCurrentIndex(i)
                return

    def _on_select_plaka(self) -> None:
        row = self.table_plaka.currentRow()
        if row < 0 or row >= len(self.plakalar):
            self._edit_plaka_index = None
            self.btn_add_plaka.setText("Ekle")
            return
        p = self.plakalar[row]
        self._edit_plaka_index = row
        self.p_ad.setText(str(p.get("ad", "") or ""))
        self.p_kalinlik.setValue(int(p.get("kalinlik_mm", 0) or 0))
        self.p_en.setValue(int(p.get("en_mm", 0) or 0))
        self.p_boy.setValue(int(p.get("boy_mm", 0) or 0))
        self.p_fiyat.setValue(float(p.get("fiyat_tl", 0) or 0))
        self.p_fire.setValue(float(p.get("fire_orani", 0) or 0))
        self.btn_add_plaka.setText("Güncelle")

    def _on_select_band(self) -> None:
        row = self.table_band.currentRow()
        if row < 0 or row >= len(self.bandlar):
            self._edit_band_index = None
            self.btn_add_band.setText("Ekle")
            return
        b = self.bandlar[row]
        self._edit_band_index = row
        self.b_ad.setText(str(b.get("ad", "") or ""))
        self.b_fiyat.setValue(float(b.get("birim_fiyat_tl_m", 0) or 0))
        self.b_fire.setValue(float(b.get("fire_orani", 0) or 0))
        self.btn_add_band.setText("Güncelle")

    def _on_select_oran(self) -> None:
        row = self.table_oran.currentRow()
        if row < 0 or row >= len(self.oranlar):
            self._edit_oran_index = None
            self.btn_add_oran.setText("Ekle")
            return
        o = self.oranlar[row]
        self._edit_oran_index = row
        self.o_ad.setText(str(o.get("ad", "") or ""))
        self.o_iscilik.setValue(float(o.get("iscilik_orani", 0) or 0))
        self.o_kar.setValue(float(o.get("kar_orani", 0) or 0))
        self.btn_add_oran.setText("Güncelle")

    def _on_select_fiyat(self) -> None:
        row = self.table_fiyat.currentRow()
        if row < 0 or row >= len(self.fiyatlar):
            self._edit_fiyat_index = None
            self.btn_add_fiyat.setText("Ekle")
            return
        f = self.fiyatlar[row]
        self._edit_fiyat_index = row
        self.f_aciklama.setText(str(f.get("aciklama", "") or ""))
        self.f_malzeme.setText(str(f.get("malzeme", "") or ""))
        self.f_fiyat.setValue(float(f.get("fiyat_tl", 0) or 0))
        self.btn_add_fiyat.setText("Güncelle")

    def edit_history_item(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self.hesaplar):
            QtWidgets.QMessageBox.information(self, "Bilgi", "Satır seçiniz.")
            return
        item = self.hesaplar[row]
        widgets_to_block = [
            self.combo_plaka,
            self.combo_band,
            self.combo_oran,
            self.spin_en,
            self.spin_boy,
            self.spin_uzun,
            self.spin_kisa,
            self.spin_adet,
            self.part_name,
        ]
        for w in widgets_to_block:
            w.blockSignals(True)

        self.part_name.setText(item.get("parca_ad", ""))
        self.spin_en.setValue(int(item.get("parca_en_mm", 0) or 0))
        self.spin_boy.setValue(int(item.get("parca_boy_mm", 0) or 0))
        self.spin_uzun.setValue(int(item.get("uzun_adet", 0) or 0))
        self.spin_kisa.setValue(int(item.get("kisa_adet", 0) or 0))
        self.spin_adet.setValue(int(item.get("adet", 1) or 1))
        self._set_combo_by_id(self.combo_plaka, item.get("plaka_id"))
        self._set_combo_by_id(self.combo_band, item.get("band_id"))
        self._set_combo_by_id(self.combo_oran, item.get("oran_id"))

        for w in widgets_to_block:
            w.blockSignals(False)

        self._edit_index = row
        self.btn_save.setText("Güncelle")
        # Hesap zorunlu: kullanıcı değişiklikten sonra "Hesapla"ya basmalı
        self._last_result = None

    def export_excel(self) -> None:
        try:
            import pandas as pd  # type: ignore
        except ImportError:
            QtWidgets.QMessageBox.warning(self, "Eksik", "pandas/openpyxl gerekli: pip install pandas openpyxl")
            return
        if not self.hesaplar:
            QtWidgets.QMessageBox.information(self, "Bilgi", "Kayıt yok.")
            return
        outfile, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Excel olarak kaydet", "hesaplar.xlsx", "Excel Files (*.xlsx)")
        if not outfile:
            return

        rows = []
        for item in self.hesaplar:
            adet = int(item.get("adet", 1) or 1)
            birim_mdf = float(item.get("mdf_maliyet", 0) or 0)
            birim_bant = float(item.get("bant_maliyet", 0) or 0)
            birim_bant_metraj = float(item.get("bant_metraj_m", 0) or 0)
            birim_bant_metraj_fireli = float(item.get("bant_metraj_fireli_m", 0) or 0)
            birim_isc = float(item.get("iscilik", 0) or 0)
            birim_kar = float(item.get("kar", 0) or 0)
            birim_toplam = float(item.get("toplam_satis", 0) or 0)
            genel_mdf = birim_mdf * adet
            genel_bant = birim_bant * adet
            genel_bant_metraj = ceil1(birim_bant_metraj * adet)
            genel_bant_metraj_fireli = ceil1(birim_bant_metraj_fireli * adet)
            genel_isc = birim_isc * adet
            genel_kar = birim_kar * adet
            genel_alan = float(item.get("parca_alan_m2", 0) or 0) * adet
            genel_toplam = birim_toplam * adet
            rows.append(
                {
                    "Parça": item.get("parca_ad", ""),
                    "Plaka": self._label_plaka(self._find_by_id(self.plakalar, item.get("plaka_id"))),
                    "Bant": self._label_band(self._find_by_id(self.bandlar, item.get("band_id"))),
                    "Oran": self._label_oran(self._find_by_id(self.oranlar, item.get("oran_id"))),
                    "Boy": item.get("parca_boy_mm", ""),
                    "En": item.get("parca_en_mm", ""),
                    "Alan (m²)": item.get("parca_alan_m2", ""),
                    "Genel Alan (m²)": genel_alan,
                    "Uzn": item.get("uzun_adet", ""),
                    "Kısa": item.get("kisa_adet", ""),
                    "Adet": adet,
                    "Birim MDF": birim_mdf,
                    "Birim Bant": birim_bant,
                    "Bant Metraj Fireli (m)": birim_bant_metraj_fireli,
                    "Parça Alanı (m²)": item.get("parca_alan_m2", ""),
                    "Birim İşçilik": birim_isc,
                    "Birim Kâr": birim_kar,
                    "Birim Toplam": birim_toplam,
                    "Genel Bant Metraj (m)": genel_bant_metraj,
                    "Genel MDF": genel_mdf,
                    "Genel Bant": genel_bant,
                    "Genel Bant Metraj Fireli (m)": genel_bant_metraj_fireli,
                    "Genel İşçilik": genel_isc,
                    "Genel Kâr": genel_kar,
                    "Genel Toplam": genel_toplam,
                }
            )

        df = pd.DataFrame(rows)
        df.to_excel(outfile, index=False)
        QtWidgets.QMessageBox.information(self, "Kaydedildi", f"Excel oluşturuldu: {outfile}")

    def export_excel_general(self) -> None:
        """Sadece genel toplam içeren basit rapor."""
        try:
            import pandas as pd  # type: ignore
        except ImportError:
            QtWidgets.QMessageBox.warning(self, "Eksik", "pandas/openpyxl gerekli: pip install pandas openpyxl")
            return
        if not self.hesaplar:
            QtWidgets.QMessageBox.information(self, "Bilgi", "Kayıt yok.")
            return
        outfile, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Excel (genel) olarak kaydet", "hesaplar_genel.xlsx", "Excel Files (*.xlsx)")
        if not outfile:
            return

        rows = []
        for item in self.hesaplar:
            adet = int(item.get("adet", 1) or 1)
            birim_toplam = float(item.get("toplam_satis", 0) or 0)
            genel_toplam = float(item.get("genel_toplam", birim_toplam * adet))
            bant_metraj_fireli = float(item.get("bant_metraj_fireli_m", 0) or 0)
            genel_bant_metraj = ceil1(bant_metraj_fireli * adet)
            rows.append(
                {
                    "Parça": item.get("parca_ad", ""),
                    "Plaka": self._label_plaka(self._find_by_id(self.plakalar, item.get("plaka_id"))),
                    "Bant": self._label_band(self._find_by_id(self.bandlar, item.get("band_id"))),
                    "Oran": self._label_oran(self._find_by_id(self.oranlar, item.get("oran_id"))),
                    "Boy": item.get("parca_boy_mm", ""),
                    "En": item.get("parca_en_mm", ""),
                    "Uzn": item.get("uzun_adet", ""),
                    "Kısa": item.get("kisa_adet", ""),
                    "Adet": adet,
                    "Bant Metraj Fireli (m)": item.get("bant_metraj_fireli_m", ""),
                    "Genel Bant Metraj (m)": genel_bant_metraj,
                    "Parça Alanı (m²)": item.get("parca_alan_m2", ""),
                    "Genel Alan (m²)": item.get("genel_alan_m2", float(item.get("parca_alan_m2", 0) or 0) * adet),
                    "Genel Toplam": genel_toplam,
                }
            )

        df = pd.DataFrame(rows)
        df.to_excel(outfile, index=False)
        QtWidgets.QMessageBox.information(self, "Kaydedildi", f"Excel (genel) oluşturuldu: {outfile}")


def prompt_for_pin(max_attempts: int = 3) -> bool:
    """Request PIN on startup. Returns True if correct, False otherwise."""
    pin = load_pin()
    for _ in range(max_attempts):
        text, ok = QtWidgets.QInputDialog.getText(
            None,
            "Giriş",
            "PIN giriniz:",
            QtWidgets.QLineEdit.EchoMode.Password,
        )
        if not ok:
            return False
        if text == pin:
            return True
        QtWidgets.QMessageBox.warning(None, "Hatalı", "PIN yanlış.")
    return False

def main() -> None:
    ensure_data_dir()
    ensure_pin_file()

    app = QtWidgets.QApplication([])
    # Dark mode (tüm arka plan siyah/t koyu)
    app.setStyle("Fusion")
    palette = QtGui.QPalette()
    palette.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor(20, 24, 28))
    palette.setColor(QtGui.QPalette.ColorRole.WindowText, QtGui.QColor(230, 230, 230))
    palette.setColor(QtGui.QPalette.ColorRole.Base, QtGui.QColor(30, 34, 38))
    palette.setColor(QtGui.QPalette.ColorRole.AlternateBase, QtGui.QColor(40, 44, 48))
    palette.setColor(QtGui.QPalette.ColorRole.ToolTipBase, QtGui.QColor(30, 34, 38))
    palette.setColor(QtGui.QPalette.ColorRole.ToolTipText, QtGui.QColor(230, 230, 230))
    palette.setColor(QtGui.QPalette.ColorRole.Text, QtGui.QColor(230, 230, 230))
    palette.setColor(QtGui.QPalette.ColorRole.Button, QtGui.QColor(30, 34, 38))
    palette.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor(230, 230, 230))
    palette.setColor(QtGui.QPalette.ColorRole.BrightText, QtGui.QColor(255, 70, 70))
    palette.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor(64, 128, 255))
    palette.setColor(QtGui.QPalette.ColorRole.HighlightedText, QtGui.QColor(0, 0, 0))
    app.setPalette(palette)
    app.setStyleSheet(
        """
        QWidget { background: #14181c; color: #e6e6e6; }
        QGroupBox { border: 1px solid #2a2f35; border-radius: 6px; margin-top: 6px; }
        QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 0 6px; color: #e6e6e6; }
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background: #1e2226; color: #e6e6e6; border: 1px solid #2f363d; border-radius: 4px; }
        QTableWidget { background: #1a1f24; alternate-background-color: #171b20; gridline-color: #2f363d; }
        QHeaderView::section { background: #1f2c3a; color: #e6e6e6; border: 1px solid #2f363d; }
        QPushButton { background: #2a323a; color: #e6e6e6; border: 1px solid #3a424a; padding: 6px 10px; border-radius: 4px; }
        QPushButton:hover { background: #33404c; }
        QPushButton:checked { background: #406080; }
        QScrollBar:vertical, QScrollBar:horizontal { background: #1a1f24; }
        """
    )

    if not prompt_for_pin():
        # Kullanıcı vazgeçti veya 3 denemede yanlış girdi
        QtWidgets.QMessageBox.information(None, "Çıkış", "Giriş yapılmadı.")
        sys.exit(0)

    win = MainWindow()
    win.show()
    app.exec()


if __name__ == "__main__":
    main()

