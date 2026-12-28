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


@unittest.skipUnless(HAS_PYQT5, "PyQt5 tidak tersedia di interpreter Python ini")
class TestConverterFlow(unittest.TestCase):
    """Alur konversi lewat MainWindow dengan data & settings sementara."""

    @classmethod
    def setUpClass(cls):
        cls._app = QApplication.instance() or QApplication([])

    def setUp(self):
        from unittest import mock
        from PyQt5.QtWidgets import QMessageBox
        from artist.core.settings import SettingsManager
        from artist.ui.main_window import MainWindow

        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.dir = Path(self._td.name)
        self.mgr = SettingsManager(path=self.dir / "settings.json")
        self.mgr.set('behavior.auto_load_last_operation', False)
        self.mgr.set('behavior.auto_load_last_testlog', False)
        self.mgr.set('behavior.confirm_exit', False)
        self.mgr.set('behavior.cache_time_metadata', False)
        self.mgr.save()
        SettingsManager._instance = self.mgr
        self.addCleanup(SettingsManager.reset_instance)

        self.questions = []

        def question(parent, title, text, *args, **kwargs):
            self.questions.append(text)
            return QMessageBox.Yes

        patcher = mock.patch.object(QMessageBox, 'question', side_effect=question)
        patcher.start()
        self.addCleanup(patcher.stop)

        self.win = MainWindow()
        self.addCleanup(self.win.close)
        self.page = self.win.converter_page
        self.state = self.win.app_state
        self.events = []
        self.toasts = []
        self.page.event_log.connect(lambda t, i, x: self.events.append((t, x)))
        self.page.toast.connect(lambda t, x: self.toasts.append((t, x)))

    def write_magali(self, times, row="{}|1.0|2.0|",
                     name="OPS522_FN277_24092026_10.txt"):
        path = self.dir / name
        lines = ["H1", "H2", "H3", "TIME|13010|13020|", "---"]
        lines += [row.format(t) for t in times]
        path.write_bytes(("\r\n".join(lines) + "\r\n").encode('utf-8'))
        return path

    def wait(self, cond, timeout=10):
        import time
        limit = time.time() + timeout
        while not cond():
            self._app.processEvents()
            self.assertLess(time.time(), limit, "timeout")
            time.sleep(0.002)
        self._app.processEvents()

    def load_source(self, path):
        from artist.core.scanner import MagaliFile
        self.state.clear_source()
        self.page._on_file_selected(MagaliFile(path, 10))
        self.wait(lambda: self.state.source is not None)

    def load_testlog(self, rows):
        path = self.dir / "TESTLOG.csv"
        path.write_text("No,Start Time,End Time,Description\n" + "".join(
            "{},{}\n".format(i + 1, r) for i, r in enumerate(rows)), encoding='utf-8')
        self.state.set_mode('testlog')
        self.page._load_testlog_file(path)
        self.page.testlog_config._toggle_select_all()
        return path

    def convert(self):
        self.events.clear()
        self.toasts.clear()
        self.questions.clear()
        self.page._on_convert()
        self.wait(lambda: not self.page._is_converting)

    def outputs(self):
        return sorted(p.name for p in self.dir.glob("*.0xl"))

    def timelog(self):
        import csv
        with open(self.dir / "TIMELOG.csv", encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))

    # ---- Data yang dilewati harus kelihatan ----

    def test_converter_warns_about_unreadable_testlog_rows(self):
        self.load_testlog(["09:00:01,09:00:02,A", "9:2,09:00:03,<B>"])
        self.assertEqual(len(self.state.testlog_rows), 1)
        warnings = [x for t, x in self.events if t == 'warning']
        self.assertEqual(len(warnings), 1)
        self.assertIn("baris 3", warnings[0])
        self.assertIn("&lt;B&gt;", warnings[0])
        self.assertIn('warning', [t for t, _ in self.toasts])

    def test_testlog_page_shows_and_keeps_unreadable_rows(self):
        path = self.dir / "T.csv"
        path.write_text("No,Start Time,End Time,Description,Pilot\n"
                        "1,09:00:01,09:00:02,A,Budi\n2,9:2,09:00:03,B,Sari\n",
                        encoding='utf-8')
        page = self.win.testlog_page
        toasts = []
        page.toast.connect(lambda t, x: toasts.append(t))
        page._load_csv(path)
        self.assertEqual(toasts, ['warning'])
        self.assertEqual(page.manager.count, 2)
        page.manager.update(0, "09:00:01", "09:00:05", "A")
        page._on_save()
        self.assertIn("2,9:2,09:00:03,B,Sari", path.read_text(encoding='utf-8'))

    def test_edit_dialog_requires_new_time_for_unreadable_row(self):
        from artist.core.testlog_parser import TestLogRow
        from artist.ui.widgets.testlog_row_modal import TestLogRowModal
        modal = TestLogRowModal(row=TestLogRow(0, "9:2", "09:03:00", "B"))
        self.addCleanup(modal.deleteLater)
        self.assertFalse(modal.save_btn.isEnabled())
        modal.start_input.set_value("09:02:00")
        self.assertTrue(modal._validate())

    def test_broken_lines_are_reported(self):
        path = self.write_magali(["09:00:0{}.000".format(i) for i in range(5)])
        path.write_bytes(path.read_bytes() + b"09:00:05.0\r\n")
        self.load_source(path)
        self.state.set_full_time(True)
        self.convert()
        self.assertTrue(any(t == 'warning' and "1 baris" in x for t, x in self.events))
        self.assertEqual(self.toasts[-1][0], 'warning')
        self.assertIn("WARNING", self.timelog()[0]['Status'])

    def test_locked_timelog_is_reported(self):
        from unittest import mock
        self.load_source(self.write_magali(
            ["09:00:0{}.000".format(i) for i in range(5)]))
        self.state.set_full_time(True)
        for returned, text in ((self.dir / "TIMELOG_2.csv", "TIMELOG_2.csv"),
                               (None, "tidak tercatat")):
            with mock.patch('artist.core.timelog_writer.append_timelog_entry',
                            return_value=returned):
                self.convert()
            self.assertTrue(any(t == 'warning' and text in x for t, x in self.events))
            self.assertIn('warning', [t for t, _ in self.toasts])

    def test_startup_in_read_only_folder_shows_message(self):
        from unittest import mock
        from artist import main as app_main
        with mock.patch.object(app_main, 'QApplication'), \
                mock.patch.object(app_main, 'QMessageBox') as box, \
                mock.patch.object(app_main, 'check_writable',
                                  side_effect=PermissionError(13, "denied")):
            with self.assertRaises(SystemExit) as ctx:
                app_main.main()
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("tidak bisa ditulis", box.critical.call_args[0][2])

    # ---- Bug 1 ----

    def test_batch_duplicate_descriptions_do_not_overwrite(self):
        self.load_source(self.write_magali(
            ["09:00:0{}.000".format(i) for i in range(9)]))
        self.load_testlog(["09:00:01,09:00:02,Trim", "09:00:03,09:00:05,TRIM",
                           "09:00:06,09:00:07,Stall"])
        self.convert()
        names = ["PD1_OPS522_FN277_24092026_{}_10.0xl".format(d)
                 for d in ("Trim", "TRIM_2", "Stall")]
        self.assertEqual(self.outputs(), sorted(names))
        self.assertEqual([r['Output File'] for r in self.timelog()], names)
        # Konversi ulang: dialog overwrite menyebut nama file yang sebenarnya
        self.convert()
        for name in names:
            self.assertEqual(self.questions[0].count(name), 1)

    # ---- Bug 2 ----

    def test_single_zero_rows_is_warning(self):
        self.load_source(self.write_magali(["09:00:00.000", "09:00:09.000"]))
        self.state.set_manual_start("15:00:00")
        self.state.set_manual_end("15:01:00")
        self.convert()
        self.assertEqual([t for t, _ in self.toasts], ['warning'])
        self.assertIn("0 baris", self.toasts[0][1])
        self.assertNotIn('success', [t for t, _ in self.events])
        self.assertEqual(self.outputs(), [])
        row = self.timelog()[0]
        self.assertTrue(row['Status'].startswith("WARNING: 0 baris"), row)
        self.assertEqual(row['Output File'], '—')

    def test_batch_zero_rows_in_summary(self):
        self.load_source(self.write_magali(
            ["09:00:0{}.000".format(i) for i in range(9)]))
        self.load_testlog(["09:00:01,09:00:02,Ada", "12:00:00,12:01:00,Kosong"])
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'warning')
        self.assertIn("1 kosong", self.toasts[-1][1])
        self.assertIn("1 sukses", self.toasts[-1][1])
        self.assertTrue(any("Kosong: <b>1</b>" in x for _, x in self.events))
        self.assertEqual([r['Status'][:16] for r in self.timelog()],
                         ['OK', 'WARNING: 0 baris'])
        self.assertEqual(len(self.outputs()), 1)

    # ---- Bug 3 ----

    def test_column_mismatch_warns_user(self):
        path = self.write_magali(["09:00:0{}.000".format(i) for i in range(9)])
        path.write_bytes(path.read_bytes().replace(
            b"09:00:04.000|1.0|2.0|", b"09:00:04.000|2.0|"))
        self.load_source(path)
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'warning')
        self.assertIn("1 baris", self.toasts[-1][1])
        self.assertTrue(any(t == 'warning' and "baris ke-10" in x
                            for t, x in self.events), self.events)
        self.assertTrue(self.timelog()[0]['Status'].startswith("WARNING: 1 baris"))
        self.assertEqual(len(self.outputs()), 1)

        self.load_testlog(["09:00:01,09:00:02,Bersih", "09:00:03,09:00:05,Cacat"])
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'warning')
        self.assertIn("1 perlu dicek", self.toasts[-1][1])
        self.assertEqual([r['Status'][:16] for r in self.timelog()][1:],
                         ['OK', 'WARNING: 1 baris'])

    # ---- Bug 4 ----

    def _shown(self, time_input):
        return ":".join(f.text() for f in (time_input.hh, time_input.mm, time_input.ss))

    def test_time_input_display_always_equals_state(self):
        from PyQt5.QtCore import Qt
        from PyQt5.QtTest import QTest

        self.win.show()
        self.win.activateWindow()
        self._app.processEvents()
        ti = self.page.slice_config.end_input
        self.state.set_manual_end("09:05:00")

        # Menit 75 -> dibatasi ke 59, di layar maupun di state
        ti.mm.setFocus()
        ti.mm.selectAll()
        QTest.keyClicks(ti.mm, "75")
        self.assertEqual(self._shown(ti), "09:59:00")
        self.assertEqual(self.state.manual_end, "09:59:00")

        # Satu digit langsung dipakai, dan mengetik digit kedua tetap bisa
        ti.mm.setFocus()
        ti.mm.selectAll()
        QTest.keyClicks(ti.mm, "1")
        self.assertEqual(self.state.manual_end, "09:01:00")
        QTest.keyClicks(ti.mm, "2")
        self.assertEqual(self._shown(ti), "09:12:00")
        self.assertEqual(self.state.manual_end, "09:12:00")

        # Dikosongkan lalu pindah -> 00
        ti.mm.setFocus()
        ti.mm.selectAll()
        QTest.keyClick(ti.mm, Qt.Key_Delete)
        self.page.slice_config.desc_input.setFocus()
        self._app.processEvents()
        self.assertEqual(self._shown(ti), "09:00:00")
        self.assertEqual(self.state.manual_end, "09:00:00")

    def test_time_input_committed_on_convert_click(self):
        # Kolom masih kosong/fokus saat Convert ditekan (tanpa event pindah fokus)
        ti = self.page.slice_config.end_input
        self.state.set_manual_end("09:05:00")
        ti.mm.clear()
        self.page.slice_config.convert_btn.click()
        self.assertEqual(self._shown(ti), "09:00:00")
        self.assertEqual(self.state.manual_end, "09:00:00")

    # ---- Bug 5 ----

    def test_colon_radio_changes_state(self):
        cm = self.page.custom_mode
        cm.radio_colon.click()
        self.assertEqual(self.state.options.limitter, 'colon')
        self.assertTrue(cm.radio_colon.isChecked())
        cm.radio_space.click()
        self.assertEqual(self.state.options.limitter, 'space')

    # ---- Bug 6 ----

    def test_midnight_manual_and_testlog(self):
        self.load_source(self.write_magali(
            ["23:55:00.000", "23:58:00.000", "00:00:00.000", "00:01:30.000",
             "00:04:59.000"]))
        label = self.page.slice_config.validation_label
        self.assertEqual((self.state.manual_start, self.state.manual_end),
                         ("23:55:01", "00:04:58"))
        self.assertTrue(label.text().startswith("✓"), label.text())
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'success', self.toasts)
        self.assertEqual(self.timelog()[-1]['Status'], 'OK')

        self.state.set_manual_start("00:03:00")
        self.state.set_manual_end("00:01:00")
        self.assertIn("Start harus < End", label.text())
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'error')

        self.state.set_manual_start("23:50:00")
        self.state.set_manual_end("00:10:00")
        self.assertIn("Start < file start", label.text())
        self.assertIn("End > file end", label.text())

        self.load_testlog(["23:57:00,00:00:30,Lintas", "00:01:00,00:02:00,Sesudah"])
        self.convert()
        self.assertIn("Success 2 Job(s)", self.toasts[-1][1])

    def test_reversed_range_still_rejected_on_normal_file(self):
        self.load_source(self.write_magali(["09:00:00.000", "09:10:00.000"]))
        self.state.set_manual_start("23:55:00")
        self.state.set_manual_end("00:04:00")
        self.assertIn("Start harus < End",
                      self.page.slice_config.validation_label.text())
        self.convert()
        self.assertEqual(self.toasts[-1][0], 'error')
        self.assertEqual(self.outputs(), [])

    def test_testlog_modal_accepts_midnight_row(self):
        from artist.core.testlog_parser import TestLogRow
        from artist.ui.widgets.testlog_row_modal import TestLogRowModal

        modal = TestLogRowModal(row=TestLogRow(0, "23:58:00", "00:02:00", "Lintas"))
        self.assertTrue(modal.save_btn.isEnabled())
        self.assertIn("tengah malam", modal.time_warning.text())
        modal = TestLogRowModal(row=TestLogRow(0, "09:10:00", "09:05:00", "Terbalik"))
        self.assertFalse(modal.save_btn.isEnabled())

    # ---- Bug 7 ----

    def test_testlog_save_reaches_converter(self):
        path = self.load_testlog(["09:01:00,09:01:30,Lama", "09:02:00,09:02:30,Dua"])
        tp = self.win.testlog_page
        tp.manager.load(path)
        tp.manager.update(0, "09:01:00", "09:01:50", "Baru")
        tp._on_save()
        row = self.state.testlog_rows[0]
        self.assertEqual((row.end, row.description), ("09:01:50", "Baru"))

        # File lain yang disimpan tidak mengganggu TestLog di Converter
        other = self.dir / "LAIN.csv"
        other.write_text("1,10:00:00,10:01:00,Lain\n", encoding='utf-8')
        tp.manager.load(other)
        tp.manager.update(0, "10:00:00", "10:01:00", "Lain2")
        tp._on_save()
        self.assertEqual(len(self.state.testlog_rows), 2)

        # Semua row dihapus lalu disimpan
        tp.manager.load(path)
        tp.manager.remove_many([0, 1])
        tp._on_save()
        self.assertFalse(self.state.has_testlog())

    def test_testlog_reload_keeps_cancel_button_while_converting(self):
        path = self.load_testlog(["09:01:00,09:01:30,Satu"])
        self.page._set_convert_running(True)
        self.state.reload_testlog(str(path))
        btn = self.page.testlog_config.convert_btn
        self.assertTrue(btn.isEnabled())
        self.assertIn("Cancel", btn.text())
        self.page._set_convert_running(False)
        self.assertNotIn("Cancel", btn.text())

    # ---- Bug 8 ----

    def test_slash_in_description_names_testlog_row(self):
        self.load_source(self.write_magali(
            ["09:00:0{}.000".format(i) for i in range(9)]))
        rows = ["09:00:01,09:00:02,Aman", "09:00:03,09:00:04,Flap 5/10",
                "09:00:05,09:00:06,A\\B"]
        self.load_testlog(rows)
        self.convert()
        self.assertEqual(self.outputs(), [])
        self.assertEqual([t for t, _ in self.toasts], ['error'])
        self.assertIn("baris #2", self.toasts[0][1])
        self.assertIn("Flap 5/10", self.toasts[0][1])
        errors = [x for t, x in self.events if t == 'error']
        self.assertTrue(any("baris #3" in x and "A\\B" in x for x in errors), errors)

        # Jalur satu baris
        self.page.testlog_config._selected = {1}
        self.convert()
        self.assertIn("baris #2", self.toasts[0][1])
        self.assertFalse((self.dir / "TIMELOG.csv").exists())

    # ---- Bug 11 ----

    def test_key_value_editor_refresh_theme(self):
        from artist.ui.theme import C
        from artist.ui.widgets.settings_widgets import KeyValueEditor

        editor = KeyValueEditor()
        editor.set_data({"PD1": "parameter1.art"})
        changes = []
        editor.changed.connect(lambda: changes.append(1))
        editor.refresh_theme()
        self.assertEqual(editor.get_data(), {"PD1": "parameter1.art"})
        self.assertEqual(editor.table.item(0, 1).foreground().color().name(),
                         C('text_1').lower())
        # Ganti tema bukan perubahan data
        self.assertEqual(changes, [])

    # ---- Bug 10 ----

    def test_toasts_limited_and_never_block_buttons(self):
        from PyQt5.QtCore import QPoint, QRect, Qt
        from artist.ui.widgets.toast import Toast

        self.win.resize(1024, 640)
        self.win.show()
        self._app.processEvents()
        for i in range(8):
            self.win.show_toast('error', "Pesan panjang nomor {} ".format(i) * 5)
        self._app.processEvents()
        toasts = [t for t in self.win.findChildren(Toast) if t.isVisible()]
        self.assertEqual(len(toasts), 3)
        self.assertTrue(any("nomor 7" in t.message for t in toasts))
        self.assertFalse(any("nomor 0" in t.message for t in toasts))

        # Convert (posisi scroll paling bawah) tidak tertutup sama sekali
        btn = self.page.slice_config.convert_btn
        scroll = self._scroll_of(btn)
        bar = scroll.verticalScrollBar()
        bar.setValue(bar.maximum())
        self._app.processEvents()
        area = QRect(btn.mapTo(self.win, QPoint(0, 0)), btn.size())
        nav = self.win.settings_btn
        header = QRect(nav.mapTo(self.win, QPoint(0, 0)), nav.size())
        for t in toasts:
            self.assertFalse(t.geometry().intersects(area))
            self.assertFalse(t.geometry().intersects(header))
            # Tombol lain di bawah toast tetap bisa diklik
            self.assertTrue(t.testAttribute(Qt.WA_TransparentForMouseEvents))

        # Saat satu toast tertutup, sisanya dirapatkan
        top = min(t.y() for t in toasts)
        max(toasts, key=lambda t: -t.y()).close()
        self._app.processEvents()
        left = [t for t in self.win.findChildren(Toast) if t.isVisible()]
        self.assertEqual(len(left), 2)
        self.assertEqual(min(t.y() for t in left), top)

    @staticmethod
    def _scroll_of(widget):
        from PyQt5.QtWidgets import QScrollArea
        while not isinstance(widget, QScrollArea):
            widget = widget.parentWidget()
        return widget

    def test_toasts_below_toolbar_on_other_pages(self):
        from PyQt5.QtCore import QPoint, QRect, Qt
        from PyQt5.QtWidgets import QAbstractItemView, QPushButton
        from artist.ui.widgets.toast import Toast

        def in_table(widget):
            # Ikon edit/hapus per baris boleh tertutup sebentar; klik tetap tembus
            while widget is not None and not isinstance(widget, QAbstractItemView):
                widget = widget.parentWidget()
            return widget is not None

        self.win.resize(1024, 640)
        self.win.show()
        for name in ('testlog', 'parameters'):
            self.win._switch_page(name)
            for i in range(3):
                self.win.show_toast('success', "Toast {}".format(i))
            self._app.processEvents()
            toasts = [t for t in self.win.findChildren(Toast) if t.isVisible()]
            for t in toasts:
                self.assertTrue(t.testAttribute(Qt.WA_TransparentForMouseEvents))
            for btn in self.win.stack.currentWidget().findChildren(QPushButton):
                if btn.isVisible() and not in_table(btn):
                    area = QRect(btn.mapTo(self.win, QPoint(0, 0)), btn.size())
                    for t in toasts:
                        self.assertFalse(t.geometry().intersects(area), btn.text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
