from flask import Flask
from app.routes import app as color_app

app = color_app

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000,debug=True)
