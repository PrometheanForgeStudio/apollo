"""A provider is added by adding its module to `tools/core/providers/` with a `PROVIDERS` tuple."""

import inspect
import unittest
from importlib import import_module
from pathlib import Path
from pkgutil import iter_modules

from tools.core import providers
from tools.core.providers import Provider
from tools.core.providers.registry import builtin_providers

FOLDER = Path(providers.__file__).parent


class Registration(unittest.TestCase):
    def test_no_provider_is_left_out(self):
        registered = {type(p) for p in builtin_providers()}
        forgotten = []
        for module in iter_modules([str(FOLDER)]):
            found = import_module(f"tools.core.providers.{module.name}")
            for name, value in vars(found).items():
                if (inspect.isclass(value) and issubclass(value, Provider) and value.__module__ == found.__name__
                        and not inspect.isabstract(value) and value not in registered
                        and not any(c is not value and issubclass(c, value) for c in registered)):
                    forgotten.append(f"{module.name}.{name}")
        self.assertEqual([], forgotten)

    def test_a_new_module_is_enough(self):
        module = FOLDER / "zz_registration_probe.py"
        module.write_text(
            "from tools.core.providers.importer import FileImport\n\n\n"
            "class Probe(FileImport):\n    id = 'registration-probe'\n    order = 2000\n\n\n"
            "PROVIDERS = (Probe,)\n",
            encoding="utf-8",
        )
        self.addCleanup(module.unlink)
        self.assertEqual("registration-probe", builtin_providers()[-1].id)


if __name__ == "__main__":
    unittest.main()
