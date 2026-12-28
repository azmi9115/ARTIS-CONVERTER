"""Offscreen UI & integration tests (PyQt5) untuk memverifikasi perbaikan UI & state."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

try:
    from PyQt5.QtWidgets import QApplication
    HAS_PYQT5 = True
except ImportError:
    HAS_PYQT5 = False


@unittest.skipUnless(HAS_PYQT5, "PyQt5 tidak tersedia di interpreter Python ini")
class TestUIFixes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def test_theme_files_bundled_and_loadable(self):
        from artist.core.paths import THEME_DIR
        from artist.main import load_stylesheet

        self.assertTrue((THEME_DIR / "dark.qss").exists())
        self.assertTrue((THEME_DIR / "light.qss").exists())

        dark_qss = load_stylesheet(font_size=13, font_family="Segoe UI", theme="dark")
        light_qss = load_stylesheet(font_size=14, font_family="Segoe UI", theme="light")
        self.assertIn("#0f1218", dark_qss)
        self.assertIn("#f5f7fa", light_qss)

    def test_app_state_uses_user_parameters_dir_and_full_time(self):
        from artist.core.paths import USER_PARAMETERS_DIR, ensure_directories
        from artist.core.settings import SettingsManager
        from artist.state.app_state import AppState, SourceFile

        ensure_directories()
        with tempfile.TemporaryDirectory() as td:
            SettingsManager._instance = SettingsManager(path=Path(td) / "settings.json")
            try:
                state = AppState()
                # DB default harus menunjuk ke USER_PARAMETERS_DIR (bukan resources/parameters)
                self.assertEqual(
                    Path(state.parameter_db_path).parent.resolve(),
                    USER_PARAMETERS_DIR.resolve(),
                )
                self.assertTrue(state.parameter_db_status['ok'])

                src = SourceFile(
                    path="D:/OPS522_FN277_24092026_10.txt",
                    name="OPS522_FN277_24092026_10.txt",
                    rate=10,
                    date="24-09-2026",
                    data_count=100,
                    param_count=3,
                    ops="522",
                    fn="277",
                    first_time="02:26:41.500",
                    last_time="02:31:15.900",
                )
                state.set_source(src)
                state.set_manual_start("02:27:00")
                state.set_manual_end("02:28:00")

                # Aktifkan Full Time -> bounds jadi full file, description jadi Fulltime
                state.set_full_time(True)
                self.assertEqual(state.manual_start, "02:26:41")
                self.assertEqual(state.manual_end, "02:31:15")
                self.assertEqual(state.description, "Fulltime")

                # Matikan Full Time -> kembali ke nilai sebelumnya
                state.set_full_time(False)
                self.assertEqual(state.manual_start, "02:27:00")
                self.assertEqual(state.manual_end, "02:28:00")

                # Cek validasi karakter terlarang pada build_output_name
                state.set_description("Bad:Name")
                out = state.build_output_name()
                self.assertFalse(out['valid'])
            finally:
                SettingsManager.reset_instance()

    def test_parameter_table_select_all_respects_filter(self):
        from artist.core.parameter_manager import Parameter
        from artist.ui.widgets.parameter_table import ParameterTable

        tbl = ParameterTable()
        # Simulasikan hasil filter: hanya orig_idx 5 dan 9 yang tampil (bukan 0 dan 1!)
        filtered = [
            (5, Parameter("13050", "DFLH", "13050", "DEG")),
            (9, Parameter("14070", "OAT", "14070", "DEGC")),
        ]
        stats = {'total': 20, 'units': 2, 'dup_keys': 0, 'dup_entries': 0, 'empty_unit': 0}
        tbl.populate(filtered, stats, ["DEG", "DEGC"])

        tbl._toggle_select_all()
        self.assertEqual(tbl.get_selected_indexes(), [5, 9])

        # Toggle lagi -> deselect visible
        tbl._toggle_select_all()
        self.assertEqual(tbl.get_selected_indexes(), [])

    def test_list_editor_refresh_theme_no_crash(self):
        from artist.ui.widgets.settings_widgets import ListEditor

        editor = ListEditor()
        editor.set_data(["PD1", "PD2"])
        # Sebelumnya crash AttributeError karena akses self.table
        editor.refresh_theme()
        self.assertEqual(editor.get_data(), ["PD1", "PD2"])

    def test_preview_dialog_streaming_normal_and_flutter(self):
        from artist.ui.dialogs.preview_dialog import PreviewDialog

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            # File Normal format dengan baris kosong setelah header (seperti output converter)
            normal_file = td_path / "PD1_OPS522_FN277_24092026_10.0xl"
            normal_file.write_text(
                "File Name           : PD1_OPS522_FN277_24092026_10\n"
                "Date Of Operation   : 24-09-2026\n"
                "Number Of Data      : 2\n"
                "Number Of Parameter : 2\n"
                "\n"
                "  IRIG TIME      13010     13020\n"
                " hh mm ss.mmm    DALH      DARH\n"
                "                 DEG       DEG\n"
                "\n"
                " 02 26 42.000   -5.30      1.53\n"
                " 02 26 42.100    123456.78 -98765.43\n",
                encoding='utf-8',
            )
            dlg = PreviewDialog(normal_file)
            self.assertEqual(dlg.table.rowCount(), 2)
            self.assertEqual(dlg.table.columnCount(), 3)
            self.assertEqual(dlg.table.item(0, 0).text(), "02 26 42.000")
            self.assertEqual(dlg.table.item(1, 1).text(), "123456.78")
            self.assertEqual(dlg.table.item(1, 2).text(), "-98765.43")
            dlg.close()

            # File Flutter format dengan nilai panjang & spasi tunggal antar kolom
            flutter_file = td_path / "PD1_OPS522_FN277_24092026_128.0xl"
            flutter_file.write_text(
                " HH_MM_S_MSEC    DALH      DARH\n"
                "\n"
                " 02:26:42.500    123456.789 -98765.4321\n",
                encoding='utf-8',
            )
            dlg2 = PreviewDialog(flutter_file)
            self.assertEqual(dlg2.table.rowCount(), 1)
            self.assertEqual(dlg2.table.columnCount(), 3)
            self.assertEqual(dlg2.table.item(0, 0).text(), "02:26:42.500")
            self.assertEqual(dlg2.table.item(0, 1).text(), "123456.789")
            self.assertEqual(dlg2.table.item(0, 2).text(), "-98765.4321")
            dlg2.close()

    def test_main_window_statusbar_tracks_state(self):
        from artist.core.settings import SettingsManager
        from artist.state.app_state import SourceFile
        from artist.ui.main_window import MainWindow

        with tempfile.TemporaryDirectory() as td:
            mgr = SettingsManager(path=Path(td) / "settings.json")
            mgr.set('behavior.auto_load_last_operation', False)
            mgr.set('behavior.auto_load_last_testlog', False)
            mgr.set('behavior.confirm_exit', False)
            mgr.save()
            SettingsManager._instance = mgr
            try:
                win = MainWindow()
                win.app_state.set_aircraft("PD2")
                self.assertEqual(win.status_aircraft.text(), "PD2")

                src = SourceFile(
                    path="D:/OPS522_FN277_24092026_10.txt",
                    name="OPS522_FN277_24092026_10.txt",
                    rate=10,
                    date="24-09-2026",
                    data_count=10,
                    param_count=2,
                    ops="522",
                    fn="277",
                )
                win.app_state.set_source(src)
                self.assertEqual(win.status_source.text(), "OPS522_FN277_24092026_10.txt")
                win.close()
            finally:
                SettingsManager.reset_instance()


if __name__ == "__main__":
    unittest.main(verbosity=2)
