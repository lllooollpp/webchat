import importlib.util

print('requests installed:', importlib.util.find_spec('requests') is not None)
