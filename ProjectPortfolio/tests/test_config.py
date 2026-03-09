import os
import pytest
from unittest.mock import patch
from app.config import Config, load_config, SERVICES, WORK_HOURS, TIMEZONE, BOOKING_DAYS_AHEAD


class TestConstants:
    def test_services_list(self):
        assert len(SERVICES) == 3
        assert SERVICES[0] == {"name": "Стрижка", "price": 1500}
        assert SERVICES[1] == {"name": "Стрижка + борода", "price": 2200}
        assert SERVICES[2] == {"name": "Детская стрижка", "price": 1200}

    def test_work_hours(self):
        assert WORK_HOURS == list(range(10, 21))
        assert WORK_HOURS[0] == 10
        assert WORK_HOURS[-1] == 20

    def test_timezone(self):
        assert TIMEZONE == "Europe/Moscow"

    def test_booking_days_ahead(self):
        assert BOOKING_DAYS_AHEAD == 7


class TestConfig:
    def test_config_dataclass(self):
        config = Config(bot_token="test_token", admin_ids=[1, 2, 3])
        assert config.bot_token == "test_token"
        assert config.admin_ids == [1, 2, 3]

    def test_config_default_admin_ids(self):
        config = Config(bot_token="test_token")
        assert config.admin_ids == []


class TestLoadConfig:
    @patch.dict(os.environ, {"BOT_TOKEN": "my_token", "ADMIN_IDS": "111,222,333"}, clear=False)
    def test_load_config_success(self):
        with patch("app.config.load_dotenv"):
            config = load_config()
        assert config.bot_token == "my_token"
        assert config.admin_ids == [111, 222, 333]

    @patch.dict(os.environ, {"BOT_TOKEN": "my_token", "ADMIN_IDS": ""}, clear=False)
    def test_load_config_empty_admin_ids(self):
        with patch("app.config.load_dotenv"):
            config = load_config()
        assert config.bot_token == "my_token"
        assert config.admin_ids == []

    @patch.dict(os.environ, {"BOT_TOKEN": "my_token"}, clear=False)
    def test_load_config_no_admin_ids_env(self):
        with patch("app.config.load_dotenv"):
            env = os.environ.copy()
            env.pop("ADMIN_IDS", None)
            with patch.dict(os.environ, env, clear=True):
                config = load_config()
        assert config.admin_ids == []

    @patch.dict(os.environ, {}, clear=True)
    def test_load_config_missing_bot_token_exits(self):
        with patch("app.config.load_dotenv"):
            with pytest.raises(SystemExit) as exc_info:
                load_config()
            assert exc_info.value.code == 1

    @patch.dict(os.environ, {"BOT_TOKEN": "tok", "ADMIN_IDS": " 10 , 20 , 30 "}, clear=False)
    def test_load_config_admin_ids_with_spaces(self):
        with patch("app.config.load_dotenv"):
            config = load_config()
        assert config.admin_ids == [10, 20, 30]
