from importlib import import_module


def test_package_import() -> None:
    import_module("llk_stack.llm_client")
