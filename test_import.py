import traceback
try:
    import app
    print("SUCCESS: app.py loaded perfectly.")
except Exception as e:
    print("ERROR LOADING APP.PY:")
    traceback.print_exc()
