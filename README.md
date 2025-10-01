# Fake News Debunking System

This project detects whether a given news article is fake or real using a Naive Bayes classifier and a Flask web interface.

## How to Use

1. Place your dataset in the `dataset/` folder as `news.csv` with columns `text` and `label`.
2. Run `train_model.py` to train and save the model.
3. Run `app.py` to start the Flask web server.
4. Use the web form to check for fake news.

## Requirements

- Flask
- scikit-learn
- pandas
