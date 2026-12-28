"""Unit tests komprehensif untuk seluruh core modules ARTISt Converter."""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

# Tambahkan src ke path untuk testing
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'src'))

from artist.core.converter import (
    ConvertJob,
    assign_unique_output_names,
    compute_job_output_path,
    do_full_convert,
    stream_magali_data,
)
from artist.core.exceptions import (
    ConversionCancelled,
    FilenameParseError,
    InvalidMagaliFileError,
    ParameterNotFoundError,
    TimeRangeError,
)
from artist.core.file_analyzer import analyze_magali_file
from artist.core.file_header import (
    create_file_header,
    create_output_filename,
    validate_output_filename,
)
from artist.core.filename_parser import (
    get_parameter_category,
    parse_magali_filename,
)
from artist.core.formatter import (
    format_data_row,
    format_flutter_header,
    format_irig_time,
    format_numeric_value,
    format_parameter_header,
)
from artist.core.magali_reader import read_magali_header
from artist.core.parameter_db import ParameterDB
from artist.core.parameter_manager import Parameter as MgrParameter
from artist.core.parameter_manager import ParameterManager
from artist.core.parameter_mapper import map_parameters
from artist.core.parlist_backup import backup_parlist
from artist.core.scanner import scan_root_directory
from artist.core.settings import SettingsManager
from artist.core.testlog_manager import TestLogManager
from artist.core.testlog_parser import parse_testlog_csv
from artist.core.time_utils import (
    adjust_time,
    check_time_range,
    create_time_boundaries,
    validate_time_format,
)
from artist.core.timelog_writer import append_timelog_entry


def _write_sample_art(path: Path) -> Path:
    path.write_text(
        "13010,DALH,13010,DEG\n"
        "13010,DUPLICATE_IGNORED,99999,RAD\n"
        "13020,DARH,13020,DEG\n"
        "14480,AYP,14480,G\n",
        encoding='utf-8',
    )
    return path


def _write_sample_magali(path: Path) -> Path:
    lines = [
        "MAGALI EXPORT HEADER 1",
        "MAGALI EXPORT HEADER 2",
        "MAGALI EXPORT HEADER 3",
        "TIME|13010|13020|14480|",
        "---",
        "02:26:41.500|-1.25|2.50|0.100|",
        "02:26:42|-5.3012|1.5345|-0.000|",
        "02:26:42.500|123456.789|-98765.4321|0.001|",
        "02:26:43.250|10.00|20.00|30.00|",
        "02:26:44.000|99.00|88.00|77.00|",
    ]
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode('utf-8'))
    return path


class TestFilenameParser(unittest.TestCase):

    def test_simple_format(self):
        info = parse_magali_filename("OPS522_FN277_24092026_10.txt")
        self.assertEqual(info.ops, "522")
        self.assertEqual(info.fn, "277")
        self.assertEqual(info.date_of_operation, "24-09-2026")
        self.assertIsNone(info.additional)
        self.assertEqual(info.data_rate, 10)

    def test_with_additional(self):
        info = parse_magali_filename("OPS522_FN277_24092026_Merge_10.txt")
        self.assertEqual(info.additional, "Merge")
        self.assertEqual(info.data_rate, 10)

    def test_rate_128(self):
        info = parse_magali_filename("OPS520_FN275_15092026_128.txt")
        self.assertEqual(info.data_rate, 128)

    def test_invalid_format(self):
        with self.assertRaises(FilenameParseError):
            parse_magali_filename("invalid_file.txt")

    def test_parameter_category(self):
        self.assertEqual(get_parameter_category("parameter1.art"), "PD1")
        self.assertEqual(get_parameter_category("parameter2.art"), "PD2")


class TestTimeUtils(unittest.TestCase):

    def test_create_boundaries(self):
        start, end = create_time_boundaries("02:26:42", "02:31:15")
        self.assertEqual(start, "02:26:42.000000")
        self.assertEqual(end, "02:31:16.000000")

    def test_invalid_time(self):
        with self.assertRaises(TimeRangeError):
            create_time_boundaries("invalid", "02:31:15")
        with self.assertRaises(TimeRangeError):
            create_time_boundaries("25:00:00", "25:10:00")
        with self.assertRaises(TimeRangeError):
            create_time_boundaries("02:60:00", "02:61:00")

    def test_validate_time_format(self):
        self.assertTrue(validate_time_format("02:26:42"))
        self.assertFalse(validate_time_format("02:26"))
        self.assertFalse(validate_time_format("25:00:00"))
        self.assertFalse(validate_time_format("12:60:00"))

    def test_adjust_time(self):
        self.assertEqual(adjust_time("02:26:42.500", 1), "02:26:43")
        self.assertEqual(adjust_time("02:26:42.500", -1), "02:26:41")


class TestFormatter(unittest.TestCase):

    def test_format_irig_time(self):
        self.assertEqual(format_irig_time("02:26:42.031"), "02 26 42.031")
        self.assertEqual(format_irig_time("02:26:42.0312"), "02 26 42.031")
        self.assertEqual(
            format_irig_time("02:26:42.031", limitter='colon'),
            "02:26:42.031",
        )

    def test_format_numeric_negative_zero(self):
        self.assertEqual(format_numeric_value("-0.00"), "0.00")
        self.assertEqual(format_numeric_value("0.00"), "0.00")
        self.assertEqual(format_numeric_value("-1.23"), "-1.23")
        self.assertEqual(
            format_numeric_value("-0.000", preserve_decimals=True), "0.000"
        )
        self.assertEqual(
            format_numeric_value("1.2345", preserve_decimals=True), "1.2345"
        )

    def test_format_data_row_standard_and_long_values(self):
        result = format_data_row("02:26:42.031", ["-5.30", "1.53", "-0.00"])
        self.assertIn("02 26 42.031", result)
        self.assertIn("-5.30", result)
        self.assertNotIn("-0.00", result)

        # Flutter mode dengan angka panjang: tidak boleh terpotong atau menempel
        long_row = format_data_row(
            "02:26:42.500",
            ["123456.789", "-98765.4321", "0.001"],
            limitter='colon',
            flutter_format=True,
        )
        self.assertIn("02:26:42.500", long_row)
        self.assertIn("123456.789", long_row)
        self.assertIn("-98765.4321", long_row)
        # Pastikan tidak menempel (ada spasi di antara 123456.789 dan -98765.4321)
        self.assertIn("123456.789 -98765.4321", long_row)


class TestFileHeader(unittest.TestCase):

    def test_output_filename(self):
        name = create_output_filename(
            parameter_type="PD1",
            ops="522",
            fn="277",
            date_of_operation="24-09-2026",
            additional="Merge",
            description="Flight Control Sweep",
            data_rate=10,
        )
        self.assertEqual(
            name,
            "PD1_OPS522_FN277_24092026_Merge_Flight Control Sweep_10.0xl",
        )

    def test_output_filename_no_description(self):
        name = create_output_filename(
            parameter_type="PD1",
            ops="522",
            fn="277",
            date_of_operation="24-09-2026",
            additional=None,
            description=None,
            data_rate=128,
        )
        self.assertEqual(name, "PD1_OPS522_FN277_24092026_128.0xl")

    def test_validate_output_filename(self):
        ok, err = validate_output_filename("PD1_OPS522_FN277_24092026_10.0xl")
        self.assertTrue(ok)
        self.assertEqual(err, "")
        ok2, err2 = validate_output_filename("PD1_bad:name.0xl")
        self.assertFalse(ok2)
        self.assertIn(":", err2)


class TestMagaliReaderAndParameters(unittest.TestCase):

    def test_read_header_and_map(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            art = _write_sample_art(td_path / "parameter1.art")
            mag = _write_sample_magali(td_path / "OPS522_FN277_24092026_10.txt")

            cols = read_magali_header(mag)
            self.assertEqual(cols, ["TIME", "13010", "13020", "14480"])

            db = ParameterDB.from_file(art)
            self.assertEqual(len(db), 3)
            # Duplikat ID -> record pertama menang
            self.assertEqual(db.must_get("13010").symbol, "DALH")

            mapped = map_parameters(cols, db)
            self.assertEqual([p.symbol for p in mapped], ["DALH", "DARH", "AYP"])

            with self.assertRaises(ParameterNotFoundError):
                map_parameters(["TIME", "UNKNOWN"], db)

    def test_invalid_magali_header(self):
        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "bad.txt"
            bad.write_text("L1\nL2\nL3\nNOT_TIME|13010|\n", encoding='utf-8')
            with self.assertRaises(InvalidMagaliFileError):
                read_magali_header(bad)

    def test_parameter_manager_crud(self):
        with tempfile.TemporaryDirectory() as td:
            art = _write_sample_art(Path(td) / "p.art")
            mgr = ParameterManager()
            mgr.load(art)
            self.assertEqual(mgr.count, 4)
            self.assertEqual(mgr.get_duplicate_map(), {"13010": 2})

            mgr.add(MgrParameter("15000", "TAS", "15000", "KTS"))
            self.assertTrue(mgr.dirty)
            self.assertEqual(mgr.count, 5)
            mgr.save()
            self.assertFalse(mgr.dirty)

            mgr2 = ParameterManager()
            mgr2.load(art)
            self.assertEqual(mgr2.count, 5)


class TestConverterPipeline(unittest.TestCase):

    def test_full_convert_normal_and_no_ms_start(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            art = _write_sample_art(td_path / "parameter1.art")
            mag = _write_sample_magali(td_path / "OPS522_FN277_24092026_10.txt")
            out_dir = td_path / "out"
            db = ParameterDB.from_file(art)

            progress_events = []
            job = ConvertJob(
                magali_path=mag,
                output_dir=out_dir,
                parameter_db=db,
                aircraft="PD1",
                start_time="02:26:42",
                end_time="02:26:43",
                description="Sweep Test",
                limitter="space",
                flutter_format=False,
                full_time=False,
            )

            expected_out = compute_job_output_path(job)
            res = do_full_convert(
                job,
                progress_cb=lambda b, t: progress_events.append((b, t)),
            )
            self.assertEqual(res.output_path, expected_out)
            self.assertTrue(res.output_path.exists())
            # Baris 02:26:42 (tanpa ms), 02:26:42.500, 02:26:43.250 harus masuk (3 baris)
            self.assertEqual(res.selected_rows, 3)
            self.assertEqual(res.param_count, 3)
            # Progress terakhir harus <= file_size dan akurat
            self.assertTrue(len(progress_events) >= 1)
            self.assertEqual(progress_events[-1][1], mag.stat().st_size)

            content = res.output_path.read_text(encoding='utf-8')
            self.assertIn("File Name", content)
            self.assertIn("Number Of Data      : 3", content)
            self.assertIn("02 26 42.000", content)
            # 02:26:44.000 adalah tepat end+1s -> harus TIDAK masuk
            self.assertNotIn("02 26 44.000", content)

    def test_comma_decimal_time_same_as_dot(self):
        """Export MAGALI dengan locale koma: '02:26:42,0701' = '02:26:42.0701'."""
        rows = ("H1\nH2\nH3\nTIME|13010|\n---\n"
                "02:26:41.9701 |1|\n"
                "02:26:42.0701 |2|\n"
                "02:26:42.9701 |3|\n"
                "02:26:43.0701 |4|\n")
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            db = ParameterDB.from_file(_write_sample_art(td_path / "parameter1.art"))
            for flutter in (False, True):
                outputs = []
                for sep in '.,':
                    folder = td_path / "{}_{}".format(ord(sep), flutter)
                    folder.mkdir()
                    mag = folder / "OPS522_FN277_24092026_10.txt"
                    mag.write_text(rows.replace('.', sep), encoding='utf-8')
                    res = do_full_convert(ConvertJob(
                        magali_path=mag, output_dir=folder, parameter_db=db,
                        aircraft="PD1", start_time="02:26:42", end_time="02:26:42",
                        description="Koma", flutter_format=flutter,
                    ))
                    self.assertEqual(res.selected_rows, 2)
                    outputs.append(res.output_path.read_text(encoding='utf-8'))
                self.assertIn("42.070", outputs[1])
                self.assertEqual(outputs[0], outputs[1])

    def test_analyzer_normalizes_comma_time(self):
        with tempfile.TemporaryDirectory() as td:
            mag = Path(td) / "OPS522_FN277_24092026_10.txt"
            mag.write_text("H1\nH2\nH3\nTIME|13010|\n---\n"
                           "02:26:41,9701 |1|\n02:26:43,0701 |2|\n", encoding='utf-8')
            meta = analyze_magali_file(mag, use_cache=False)
            self.assertEqual(meta['first_time'], "02:26:41.9701")
            self.assertEqual(meta['last_time'], "02:26:43.0701")

    def test_exact_start_3_decimal_included(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            art = _write_sample_art(td_path / "parameter1.art")
            mag = td_path / "OPS522_FN277_24092026_10.txt"
            mag.write_text(
                "H1\nH2\nH3\nTIME|13010|\n---\n"
                "02:26:41.900|1.0|\n"
                "02:26:42.000|2.0|\n"
                "02:26:42.900|3.0|\n"
                "02:26:43.000|4.0|\n",
                encoding='utf-8',
            )
            db = ParameterDB.from_file(art)
            job = ConvertJob(
                magali_path=mag,
                output_dir=td_path,
                parameter_db=db,
                aircraft="PD1",
                start_time="02:26:42",
                end_time="02:26:42",
                description="OneSec",
            )
            res = do_full_convert(job)
            # Harus mencakup 02:26:42.000 dan 02:26:42.900 (2 baris), exclude 02:26:43.000
            self.assertEqual(res.selected_rows, 2)
            text = res.output_path.read_text(encoding='utf-8')
            self.assertIn("02 26 42.000", text)
            self.assertIn("02 26 42.900", text)
            self.assertNotIn("02 26 43.000", text)

    def test_full_convert_flutter_and_full_time(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            art = _write_sample_art(td_path / "parameter1.art")
            mag = _write_sample_magali(td_path / "OPS522_FN277_24092026_128.txt")
            db = ParameterDB.from_file(art)

            job = ConvertJob(
                magali_path=mag,
                output_dir=td_path,
                parameter_db=db,
                aircraft="PD1",
                start_time="02:26:42",  # harus diabaikan saat full_time=True
                end_time="02:26:42",
                description="Fulltime",
                limitter="colon",
                flutter_format=True,
                full_time=True,
            )
            res = do_full_convert(job)
            # Semua 5 baris data di file harus ikut terkonversi!
            self.assertEqual(res.selected_rows, 5)
            lines = res.output_path.read_text(encoding='utf-8').splitlines()
            self.assertTrue(lines[0].startswith(" HH_MM_S_MSEC"))
            self.assertIn("02:26:41.500", "\n".join(lines))
            self.assertIn("02:26:44.000", "\n".join(lines))
            self.assertIn("123456.789 -98765.4321", "\n".join(lines))

    def test_stream_cancel(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            mag = td_path / "OPS522_FN277_24092026_10.txt"
            header = ["H1", "H2", "H3", "TIME|13010|", "---"]
            rows = ["02:26:42.000|1.00|" for _ in range(10005)]
            mag.write_text("\n".join(header + rows) + "\n", encoding='utf-8')
            tmp_out = td_path / "out.tmp"

            with self.assertRaises(ConversionCancelled):
                stream_magali_data(
                    magali_file=mag,
                    start_key="00:00:00.000000",
                    end_key="23:59:59.000000",
                    output_temp=tmp_out,
                    cancel_check=lambda: True,
                )


class TestUniqueBatchOutput(unittest.TestCase):
    """Bug 1: job dalam satu batch tidak boleh saling menimpa."""

    def _jobs(self, td, descs, **kw):
        art = _write_sample_art(td / "parameter1.art")
        mag = _write_sample_magali(td / "OPS522_FN277_24092026_10.txt")
        db = ParameterDB.from_file(art)
        return [ConvertJob(magali_path=mag, output_dir=td / "out", parameter_db=db,
                           aircraft="PD1", start_time="02:26:42",
                           end_time="02:26:43", description=d, **kw)
                for d in descs]

    def test_duplicates_get_suffix_and_header_matches(self):
        with tempfile.TemporaryDirectory() as td:
            jobs = self._jobs(Path(td), ["Trim", "trim", "Stall", "Trim", "Trim_2"])
            assign_unique_output_names(jobs)
            planned = [compute_job_output_path(j).name for j in jobs]
            base = "PD1_OPS522_FN277_24092026_{}_10.0xl"
            # Trim_2 & Stall tidak bentrok dengan nama asli lain -> tidak berubah
            self.assertEqual(planned, [base.format(d) for d in (
                "Trim", "trim_3", "Stall", "Trim_4", "Trim_2")])
            for job, name in zip(jobs, planned):
                res = do_full_convert(job)
                self.assertEqual(res.output_path.name, name)
                first = res.output_path.read_text(encoding='utf-8').splitlines()[0]
                self.assertEqual(first.split(": ", 1)[1] + ".0xl", name)
            self.assertEqual(len(list((Path(td) / "out").glob("*.0xl"))), 5)

    def test_original_filename_mode(self):
        with tempfile.TemporaryDirectory() as td:
            jobs = self._jobs(Path(td), ["A", "B", "C"], use_original=True)
            assign_unique_output_names(jobs)
            self.assertEqual(
                [compute_job_output_path(j).name for j in jobs],
                ["PD1_OPS522_FN277_24092026_10.0xl",
                 "PD1_OPS522_FN277_24092026_2_10.0xl",
                 "PD1_OPS522_FN277_24092026_3_10.0xl"])


class TestConversionWarnings(unittest.TestCase):
    """Bug 2 & 3: hasil kosong dan baris yang tidak cocok dengan header."""

    def _convert(self, td, start="02:26:41", end="02:26:44"):
        art = _write_sample_art(td / "parameter1.art")
        mag = td / "OPS522_FN277_24092026_10.txt"
        if not mag.exists():
            _write_sample_magali(mag)
        return do_full_convert(ConvertJob(
            magali_path=mag, output_dir=td / "out",
            parameter_db=ParameterDB.from_file(art), aircraft="PD1",
            start_time=start, end_time=end, description="X"))

    def test_zero_rows_does_not_touch_existing_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            good = self._convert(td)
            before = good.output_path.read_bytes()
            res = self._convert(td, "15:00:00", "15:01:00")
            self.assertEqual(res.selected_rows, 0)
            self.assertEqual(res.output_path, good.output_path)
            self.assertEqual(good.output_path.read_bytes(), before)
            good.output_path.unlink()
            self._convert(td, "15:00:00", "15:01:00")
            self.assertEqual(list((td / "out").iterdir()), [])

    def _mismatch(self, header, rows):
        """Return (jumlah baris tidak cocok, nomor baris pertama, isi output)."""
        with tempfile.TemporaryDirectory() as tmp:
            mag = Path(tmp) / "m.txt"
            out = Path(tmp) / "o.tmp"
            mag.write_text("\n".join(["H1", "H2", "H3", header, "---"] + rows) + "\n",
                           encoding='utf-8')
            res = stream_magali_data(mag, None, None, out, full_time=True)
            self.assertEqual(res.selected_rows, len(rows))  # tidak ada yang dibuang
            return res.mismatched_rows, res.first_mismatch_line

    def test_column_mismatch_counted(self):
        T = "09:00:0{}.000|"
        full = [T.format(i) + "1|2|3|" for i in range(3)]
        # Kurang satu, lebih satu, dan tanpa nilai sama sekali
        bad = [T.format(4) + "1|3|", T.format(5) + "1|2|3|4|", T.format(6)]
        self.assertEqual(self._mismatch("TIME|A|B|C|", full + bad), (3, 9))
        self.assertEqual(self._mismatch("TIME|A|B|C|", full), (0, 0))

    def test_empty_last_value_is_not_mismatch(self):
        T = "09:00:0{}.000|"
        # Delimiter penutup + nilai terakhir kosong
        self.assertEqual(self._mismatch(
            "TIME|A|B|C|", [T.format(0) + "1|2|3|", T.format(1) + "1|2||"]), (0, 0))
        # File tanpa delimiter penutup: '1|2|' berarti nilai terakhir kosong
        self.assertEqual(self._mismatch(
            "TIME|A|B|C", [T.format(0) + "1|2|", T.format(1) + "1|2|3"]), (0, 0))
        # Header memakai penutup tetapi datanya tidak
        self.assertEqual(self._mismatch(
            "TIME|A|B|C|", [T.format(0) + "1|2|", T.format(1) + "1|2|3"]), (0, 0))
        # Header tanpa penutup tetapi datanya memakai penutup -> '1|3|' kurang kolom
        self.assertEqual(self._mismatch(
            "TIME|A|B|C", [T.format(0) + "1|3|", T.format(1) + "1|2|3|"]), (1, 6))
        # Kolom header tak bernama di akhir
        self.assertEqual(self._mismatch(
            "TIME|A|B||", [T.format(0) + "1|2||"]), (0, 0))

    def test_mismatch_only_counts_selected_range(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            mag = _write_sample_magali(td / "OPS522_FN277_24092026_10.txt")
            data = mag.read_bytes().replace(b"|10.00|20.00|30.00|", b"|10.00|30.00|")
            mag.write_bytes(data)
            res = self._convert(td)
            self.assertEqual((res.mismatched_rows, res.first_mismatch_line), (1, 9))
            self.assertEqual(self._convert(td, end="02:26:42").mismatched_rows, 0)


class TestMidnight(unittest.TestCase):
    """Bug 6: data yang melewati tengah malam."""

    CROSSING = ["23:55:00.000", "23:58:00.000", "23:59:59.500", "00:00:00.000",
                "00:01:30.000", "00:04:00.500", "00:04:59.000"]
    NORMAL = ["09:00:00.000", "09:05:00.000", "09:10:00.000"]

    def _setup(self, td, times):
        art = _write_sample_art(td / "parameter1.art")
        mag = td / "OPS522_FN277_24092026_10.txt"
        mag.write_text("H1\nH2\nH3\nTIME|13010|\n---\n" + "".join(
            "{}|1.0|\n".format(t) for t in times), encoding='utf-8')
        return mag, ParameterDB.from_file(art)

    def _times(self, times, start, end):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            mag, db = self._setup(td, times)
            res = do_full_convert(ConvertJob(
                magali_path=mag, output_dir=td, parameter_db=db, aircraft="PD1",
                start_time=start, end_time=end, description="M"))
            if not res.selected_rows:
                return []
            lines = res.output_path.read_text(encoding='utf-8').splitlines()[9:]
            return [ln[1:13].replace(' ', ':') for ln in lines]

    def test_convert_ranges(self):
        c = self.CROSSING
        self.assertEqual(self._times(c, "23:55:00", "00:04:00"), c[:6])
        self.assertEqual(self._times(c, "23:58:00", "00:00:00"), c[1:4])
        self.assertEqual(self._times(c, "00:01:00", "00:02:00"), c[4:5])
        self.assertEqual(self._times(c, "23:57:00", "23:59:59"), c[1:3])
        self.assertEqual(self._times(self.NORMAL, "09:01:00", "09:06:00"),
                         self.NORMAL[1:2])

    def test_reversed_range_rejected_on_normal_file(self):
        with self.assertRaises(TimeRangeError):
            self._times(self.NORMAL, "09:06:00", "09:01:00")
        # Satu baris jam rusak di tengah file bukan pergantian hari
        glitch = ["14:00:00.000", "00:00:00.000", "14:00:01.000", "14:10:00.000"]
        with self.assertRaises(TimeRangeError):
            self._times(glitch, "14:05:00", "14:01:00")

    def test_analyzer_detects_crossing(self):
        with tempfile.TemporaryDirectory() as tmp:
            for times, expected in (
                    (self.CROSSING, True), (self.NORMAL, False),
                    (["14:00:00.000", "00:00:00.000", "14:00:01.000"], False),
                    (["09:00:00.000", "22:00:00.000"], False)):
                mag, _ = self._setup(Path(tmp), times)
                meta = analyze_magali_file(mag, use_cache=False)
                self.assertIs(meta['crosses_midnight'], expected, times)

    def test_check_time_range(self):
        cross = ("23:55:00.000", "00:04:59.000", True)
        normal = ("09:00:00.000", "09:10:00.000", False)
        ok = lambda s, e, f: check_time_range(s, e, *f)[0]
        self.assertTrue(ok("23:55:00", "00:04:00", cross))
        self.assertTrue(ok("23:50:00", "00:10:00", cross))
        self.assertTrue(ok("00:01:00", "00:02:00", cross))
        self.assertTrue(ok("23:56:00", "23:57:00", cross))
        self.assertFalse(ok("00:02:00", "00:01:00", cross))
        self.assertFalse(ok("00:02:00", "23:57:00", cross))
        self.assertFalse(ok("23:57:00", "23:57:00", cross))
        self.assertFalse(ok("23:55:00", "00:04:00", normal))
        self.assertFalse(ok("09:06:00", "09:01:00", normal))
        self.assertTrue(ok("09:01:00", "09:06:00", normal))

    def test_testlog_editor_validation(self):
        mgr = TestLogManager()
        mgr.add("23:58:00", "00:02:00", "Lewat tengah malam")
        mgr.add("09:10:00", "09:05:00", "Terbalik")
        issues = mgr.validate_all()
        self.assertEqual([i.is_error for i in issues if i.row_index == 0], [False])
        self.assertIn(True, [i.is_error for i in issues if i.row_index == 1])


class TestNonUtf8Source(unittest.TestCase):
    """Bug 9: analyzer & header reader setoleran converter."""

    def test_latin1_byte_in_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            mag = _write_sample_magali(td / "OPS522_FN277_24092026_10.txt")
            mag.write_bytes(mag.read_bytes().replace(b"|2.50|", b"|2.50\xb0|"))
            self.assertEqual(read_magali_header(mag)[0], "TIME")
            meta = analyze_magali_file(mag, use_cache=False)
            self.assertEqual(meta['data_count'], 5)
            art = _write_sample_art(td / "parameter1.art")
            res = do_full_convert(ConvertJob(
                magali_path=mag, output_dir=td, parameter_db=ParameterDB.from_file(art),
                aircraft="PD1", start_time="", end_time="", description="F",
                full_time=True))
            self.assertEqual(res.selected_rows, 5)


class TestTestLogKeepsData(unittest.TestCase):
    """Save TestLog tidak boleh menghilangkan baris atau kolom dari file."""

    def _write(self, text, encoding='utf-8'):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / "TESTLOG.csv"
        path.write_bytes(text.encode(encoding))
        return path

    def test_unreadable_rows_and_extra_columns_survive_save(self):
        path = self._write(
            "TESTLOG N219,,,,\n"
            "No,Start Time,End Time,Description,Pilot\n"
            "1,09:00:00,09:01:00,A,Budi\n"
            "2,9:2,09:03:00,B,Sari\n"
            "3,09:04:00,,C,Sari\n"
            "4,09.05.00,09.06.00,D,Budi\n"
            "5,09:07:00\n")
        mgr = TestLogManager()
        mgr.load(path)
        self.assertEqual(mgr.count, 5)
        self.assertEqual([r.description for r in mgr.unreadable_rows()], ["B", "C", ""])
        self.assertEqual({i.row_index for i in mgr.validate_all() if i.is_error}, {1, 2, 4})
        self.assertEqual(mgr.rows[3].start, "09:05:00")

        mgr.update(0, "09:00:10", "09:01:00", "A2")
        mgr.add("09:10:00", "09:11:00", "baru")
        mgr.save()
        self.assertEqual(path.read_text(encoding='utf-8').splitlines(), [
            "TESTLOG N219,,,,",
            "No,Start Time,End Time,Description,Pilot",
            "1,09:00:10,09:01:00,A2,Budi",
            "2,9:2,09:03:00,B,Sari",
            "3,09:04:00,,C,Sari",
            "4,09:05:00,09:06:00,D,Budi",
            "5,09:07:00,,,",
            "6,09:10:00,09:11:00,baru,",
        ])

    def test_parser_returns_only_convertible_rows(self):
        path = self._write("No,Start Time,End Time,Description\n"
                           "1,09:00:00,09:01:00,A\n2,9:2,09:03:00,B\n")
        self.assertEqual([r.description for r in parse_testlog_csv(path)], ["A"])
        from artist.core.testlog_parser import read_testlog
        bad = read_testlog(path).unreadable_rows()
        self.assertEqual([(r.line_no, r.start) for r in bad], [(3, "9:2")])

    def test_semicolon_csv(self):
        text = ("No;Start Time;End Time;Description;Date\n"
                "1;09:00:00;09:01:00;Trim, flap;04/09/2026\n")
        for encoding in ('utf-8', 'utf-8-sig'):
            path = self._write(text, encoding)
            mgr = TestLogManager()
            mgr.load(path)
            self.assertEqual(mgr.rows[0].description, "Trim, flap")
            mgr.save()
            self.assertEqual(path.read_bytes().decode(encoding).splitlines(), text.splitlines())
            self.assertEqual(path.read_bytes()[:3] == b'\xef\xbb\xbf', encoding == 'utf-8-sig')

    def test_headerless_formats(self):
        for text in ("1,09:00:00,09:01:00,Engine start to end,X\n2,9:2,09:03:00,B,Y\n",
                     "9:2,09:03:00,B\n09:00:00,09:01:00,Engine start to end\n"):
            path = self._write(text)
            mgr = TestLogManager()
            mgr.load(path)
            mgr.save()
            mgr.load(path)
            self.assertEqual({(r.start, r.description) for r in mgr.rows},
                             {("09:00:00", "Engine start to end"), ("9:2", "B")})
            self.assertEqual(",B,Y" in path.read_text(encoding='utf-8'), ",Y" in text)

    def test_merge_keeps_unreadable_rows(self):
        a = self._write("No,Start Time,End Time,Description,Pilot\n1,09:00:00,09:01:00,A,Budi\n")
        b = self._write("No;Pilot;Start Time;End Time;Description\n1;Sari;9:2;09:03:00;B\n")
        mgr = TestLogManager()
        mgr.load(a)
        self.assertEqual(mgr.merge_with(b), 1)
        mgr.save()
        self.assertIn(",9:2,09:03:00,B,Sari", a.read_text(encoding='utf-8'))

    def test_not_a_testlog(self):
        for text in ("", "abc\ndef\n", "No,Start Time,End Time,Description\n"):
            with self.assertRaises(ValueError):
                TestLogManager().load(self._write(text))


class TestParameterEncoding(unittest.TestCase):

    def test_bom_and_ansi_files(self):
        text = "13010,DALH,13010,\u00b0C\n13020,DARH,13020,DEG\n"
        with tempfile.TemporaryDirectory() as td:
            for encoding in ('utf-8', 'utf-8-sig', 'cp1252'):
                path = Path(td) / "p.art"
                path.write_bytes(text.encode(encoding))
                db = ParameterDB.from_file(path)
                self.assertEqual(len(db), 2)
                self.assertEqual(db.must_get('13010').unit, "\u00b0C")
                mgr = ParameterManager()
                mgr.load(path)
                self.assertEqual(mgr.entries[0].key, '13010')
                self.assertEqual(mgr.parse_csv(path)[0].unit, "\u00b0C")
                mgr.save()
                self.assertEqual(path.read_bytes(), text.encode(encoding))


class TestBrokenLines(unittest.TestCase):
    """Baris tanpa '|' (terpotong) dihitung, tidak hilang diam-diam."""

    def _convert(self, rows, **kw):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            mag = td_path / "OPS522_FN277_24092026_10.txt"
            mag.write_text("H1\nH2\nH3\nTIME|13010|\n---\n" + "\n".join(rows) + "\n",
                           encoding='utf-8')
            return do_full_convert(ConvertJob(
                magali_path=mag, output_dir=td_path,
                parameter_db=ParameterDB.from_file(_write_sample_art(td_path / "p.art")),
                aircraft="PD1", start_time="09:00:01", end_time="09:00:02",
                description="x", **kw))

    ROWS = ["09:00:00.0", "09:00:01.0|1|", "09:00:01.5", "09:0", "", "09:00:02.0|2|",
            "09:00:03.0|3|", "09:00:04.0"]

    def test_counted_in_range(self):
        res = self._convert(self.ROWS)
        self.assertEqual((res.selected_rows, res.broken_rows, res.first_broken_line), (2, 2, 8))
        self.assertEqual(res.mismatched_rows, 0)

    def test_counted_full_time(self):
        res = self._convert(self.ROWS, full_time=True)
        self.assertEqual((res.selected_rows, res.broken_rows, res.first_broken_line), (3, 4, 6))

    def test_clean_file(self):
        # Header MAGALI asli ditutup garis pemisah pada baris ke-6
        res = self._convert(["-" * 80, "09:00:01.0|1|", "", "  "], full_time=True)
        self.assertEqual((res.selected_rows, res.broken_rows), (1, 0))


class TestTestLogAndScannerAndUtils(unittest.TestCase):

    def test_timelog_locked_goes_to_second_file(self):
        from unittest import mock
        with tempfile.TemporaryDirectory() as td:
            real_open = open

            def fake_open(path, mode='r', *args, **kwargs):
                if Path(path).name == 'TIMELOG.csv' and 'a' in mode:
                    raise PermissionError(13, "Permission denied")
                return real_open(path, mode, *args, **kwargs)

            args = (Path(td), "1", "2", "x", "o.0xl", 10, "PD1")
            append_timelog_entry(*args)
            with mock.patch('builtins.open', side_effect=fake_open):
                self.assertEqual(append_timelog_entry(*args).name, 'TIMELOG_2.csv')
            self.assertEqual(append_timelog_entry(*args).name, 'TIMELOG.csv')
            self.assertEqual(len((Path(td) / 'TIMELOG_2.csv').read_text().splitlines()), 2)


    def test_testlog_parser_and_manager(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            csv1 = td_path / "tl1.csv"
            csv1.write_text(
                "No,Start Time,End Time,Description\n"
                "1,03:10:00,03:15:00,Second Event\n"
                "2,99:99:99,99:99:99,Invalid Time Must Be Skipped\n",
                encoding='utf-8',
            )
            csv2 = td_path / "tl2.csv"
            csv2.write_text(
                "03:05:00,03:08:00,First Event\n",
                encoding='utf-8',
            )

            rows1 = parse_testlog_csv(csv1)
            self.assertEqual(len(rows1), 1)
            self.assertEqual(rows1[0].description, "Second Event")

            mgr = TestLogManager()
            mgr.load(csv1)
            merged_n = mgr.merge_with(csv2)
            self.assertEqual(merged_n, 1)
            # merge_with harus sudah auto-sort by start time
            self.assertEqual(mgr.rows[0].start, "03:05:00")
            self.assertEqual(mgr.rows[1].start, "03:10:00")
            # Baris yang tidak terbaca tetap ada dan ditandai, bukan dibuang
            self.assertEqual({i.row_index for i in mgr.validate_all()}, {2})

    def test_scanner_and_analyzer(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            op = root / "OPS522_FN277_24092026"
            (op / "04 TestLog").mkdir(parents=True)
            fp = op / "05 Export Data" / "01 Flight Physic"
            fp.mkdir(parents=True)
            (op / "05 Export Data" / "00 Export Parameter List").mkdir(parents=True)

            mag = _write_sample_magali(fp / "OPS522_FN277_24092026_10.txt")

            ops = scan_root_directory(root)
            self.assertEqual(len(ops), 1)
            self.assertEqual(len(ops[0].focus_folders), 1)
            self.assertEqual(ops[0].focus_folders[0].name, "01 Flight Physic")

            meta = analyze_magali_file(mag, use_cache=False)
            self.assertEqual(meta['param_count'], 3)
            self.assertEqual(meta['data_count'], 5)
            self.assertEqual(meta['first_time'], "02:26:41.500")
            self.assertEqual(meta['last_time'], "02:26:44.000")

    def test_timelog_csv_and_txt(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            p_csv = append_timelog_entry(
                out, "02:00:00", "02:05:00", "Desc", "out.0xl", 10, "PD1", 1.25, "OK", "csv"
            )
            self.assertTrue(p_csv.exists())
            self.assertIn("Start Time", p_csv.read_text(encoding='utf-8'))

            p_txt = append_timelog_entry(
                out, "02:00:00", "02:05:00", "Desc", "out.0xl", 10, "PD1", 1.25, "OK", "txt"
            )
            self.assertTrue(p_txt.exists())
            self.assertEqual(p_txt.name, "TIMELOG.txt")
            self.assertIn("Start Time\tEnd Time", p_txt.read_text(encoding='utf-8'))

    def test_parlist_backup_modes(self):
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            art = _write_sample_art(td_path / "parameter1.art")
            out = td_path / "out"

            self.assertIsNone(backup_parlist(art, out, mode='never'))

            b1 = backup_parlist(art, out, mode='per_session')
            self.assertIsNotNone(b1)
            self.assertTrue(b1.exists())

            b2 = backup_parlist(art, out, mode='per_convert')
            b3 = backup_parlist(art, out, mode='per_convert')
            self.assertIsNotNone(b2)
            self.assertIsNotNone(b3)
            self.assertNotEqual(b2, b3)

    def test_settings_migration_v1_to_v2(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "settings.json"
            cfg_path.write_text(
                '{"last_root_folder": "D:/Data", "last_testlog_folder": "D:/TL"}',
                encoding='utf-8',
            )
            mgr = SettingsManager(path=cfg_path)
            self.assertEqual(mgr.get('version'), 2)
            self.assertEqual(mgr.get('folders.last_root_folder'), "D:/Data")
            self.assertEqual(mgr.get('folders.last_testlog_root'), "D:/TL")
            self.assertEqual(mgr.get('ui.theme'), "dark")


if __name__ == "__main__":
    unittest.main(verbosity=2)
