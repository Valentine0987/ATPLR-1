import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from delivery_system.cli import ConsoleApp
from delivery_system.storage import AppConfig


def run_session(answers, config=None):
    """Запускає меню з підставленим введенням; повертає вивід і застосунок."""
    app = ConsoleApp(config or AppConfig())
    output = io.StringIO()
    with patch("builtins.input", side_effect=list(answers) + [EOFError()]), redirect_stdout(output):
        app.run()
    return output.getvalue(), app


class CliTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.config = AppConfig(data_file=str(root / "state.pkl"), report_file=str(root / "report.csv"), page_size=2)

    def tearDown(self):
        self.directory.cleanup()

    def test_exit_autosaves(self):
        output, _ = run_session(["0"], self.config)
        self.assertIn("Завершення роботи", output)
        self.assertTrue(Path(self.config.data_file).exists())

    def test_unknown_command_is_handled(self):
        output, _ = run_session(["77", "0"], self.config)
        self.assertIn("Невідома команда", output)

    def test_text_instead_of_number_does_not_crash(self):
        answers = ["17", "3", "R-01", "Іван", "+380671234567", "вул. Тестова", "abc", "0"]
        output, app = run_session(answers, self.config)
        self.assertIn("очікувалось число", output)
        self.assertEqual(len(app.manager), 6)
        self.assertIn("Завершення роботи", output)

    def test_business_rule_error_returns_to_menu(self):
        answers = ["17", "3", "R-01", "Іван", "+380671234567", "вул. Тестова", "500", "99", "5", "1", "ні", "0"]
        output, app = run_session(answers, self.config)
        self.assertIn("Вага замовлення повинна бути", output)
        self.assertEqual(len(app.manager), 6)

    def test_create_delivery_success(self):
        answers = ["17", "3", "R-01", "Іван", "+380671234567", "вул. Тестова", "500", "2", "5", "2", "3", "0"]
        output, app = run_session(answers, self.config)
        self.assertIn("Доставку створено", output)
        self.assertEqual(len(app.manager), 7)
        self.assertEqual(app.manager["ORD-0007"].priority_level, 3)

    def test_missing_order_reports_error(self):
        output, _ = run_session(["2", "ORD-9999", "0"], self.config)
        self.assertIn("Доставку ORD-9999 не знайдено", output)

    def test_paging_and_stop(self):
        output, _ = run_session(["17", "1", "q", "0"], self.config)
        self.assertIn("Сторінка 1", output)
        self.assertNotIn("Сторінка 2", output)

    def test_restore_after_restart(self):
        run_session(["17", "0"], self.config)
        output, app = run_session(["0"], self.config)
        self.assertIn("Стан відновлено", output)
        self.assertEqual(len(app.manager), 6)

    def test_edit_rollback_message(self):
        answers = ["17", "4", "ORD-0003", "1", "500", "0"]
        output, app = run_session(answers, self.config)
        self.assertIn("Відстань доставки повинна бути", output)
        self.assertEqual(app.manager["ORD-0003"].distance_km, 5.0)

    def test_statistics_search_and_export(self):
        answers = ["17", "14", "8", "кост", "20", "0"]
        output, _ = run_session(answers, self.config)
        self.assertIn("Усього доставок: 6", output)
        self.assertIn("Костянтин Іваненко", output)
        self.assertTrue(Path(self.config.report_file).exists())

    def test_view_commands(self):
        answers = ["17", "2", "ORD-0001", "9", "3", "", "9", "", "2", "10", "2", "ні", "11",
                   "12", "CR-01", "13", "15", "14", "0"]
        output, _ = run_session(answers, self.config)
        self.assertIn("Історія статусів", output)
        self.assertIn("Результати фільтрації", output)
        self.assertIn("Сортування: Час доставки", output)
        self.assertIn("Активні доставки за пріоритетом", output)
        self.assertIn("Замовлення кур'єра Іван Сушильний", output)
        self.assertIn("Прострочені доставки", output)
        self.assertIn("--- Ресторани ---", output)
        self.assertNotIn("Критична", output)

    def test_workflow_commands(self):
        answers = ["17", "6", "ORD-0003", "CR-03", "5", "ORD-0003", "1", "5", "ORD-0003", "1",
                   "7", "ORD-0005", "16", "Максим Новий", "+380501112200", "18", "19", "20", "0"]
        output, app = run_session(answers, self.config)
        self.assertIn("прийняв замовлення ORD-0003", output)
        self.assertIn("Видалено: ORD-0005", output)
        self.assertIn("Кур'єра додано: CR-04", output)
        self.assertIn("Стан відновлено. Доставок: 5", output)
        self.assertEqual(len(app.manager), 5)

    def test_invalid_menu_choices(self):
        answers = ["9", "0", "9", "abc", "10", "9", "x", "5", "ORD-0006", "4", "ORD-0003", "9", "0"]
        output, _ = run_session(["17"] + answers + ["0"], self.config)
        self.assertIn("оберіть число від 1 до 5", output)
        self.assertIn("статус змінити не можна", output)
        self.assertNotIn("Критична", output)

    def test_eof_triggers_autosave(self):
        output, _ = run_session([], self.config)
        self.assertIn("Ввід перервано", output)


if __name__ == "__main__":
    unittest.main()
