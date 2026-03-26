from flask import Flask
app = Flask(__name__)
@app.route('/')
def hello(): return "Port 5005 is working!"
if __name__ == '__main__':
    print("Starting test server on 5005...")
    app.run(port=5005)
