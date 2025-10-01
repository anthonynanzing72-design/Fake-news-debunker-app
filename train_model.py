import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.metrics import classification_report, accuracy_score
import pickle
import os

# ----------------------------
# Load datasets
# ----------------------------
fake_df = pd.read_csv("dataset/Fake.csv")
real_df = pd.read_csv("dataset/True.csv")

# ----------------------------
# Merge title + text
# ----------------------------
fake_df['content'] = fake_df['title'].fillna('') + " " + fake_df['text'].fillna('')
real_df['content'] = real_df['title'].fillna('') + " " + real_df['text'].fillna('')

# Add labels
fake_df['label'] = 'FAKE'
real_df['label'] = 'REAL'

# Keep only content + label
df = pd.concat([fake_df[['content', 'label']], real_df[['content', 'label']]], ignore_index=True)

# Drop empty rows
df = df.dropna()
df = df[df['content'].str.strip() != '']

print("✅ Dataset loaded successfully!")
print("Label distribution:\n", df['label'].value_counts())

# ----------------------------
# Split dataset
# ----------------------------
X_train, X_test, y_train, y_test = train_test_split(
    df['content'], df['label'], test_size=0.2, random_state=42
)

# ----------------------------
# Vectorize text (TF-IDF with bigrams)
# ----------------------------
vectorizer = TfidfVectorizer(
    stop_words='english',
    max_df=0.8,       # ignore words too common
    min_df=5,         # ignore words too rare
    ngram_range=(1, 2)  # unigrams + bigrams
)

X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

# ----------------------------
# Train model (Naive Bayes)
# ----------------------------
model = MultinomialNB()
model.fit(X_train_vec, y_train)

# ----------------------------
# Evaluate
# ----------------------------
y_pred = model.predict(X_test_vec)
print("\n📊 Model Evaluation:")
print("Accuracy:", accuracy_score(y_test, y_pred))
print("\nClassification Report:\n", classification_report(y_test, y_pred))

# ----------------------------
# Save model and vectorizer
# ----------------------------
os.makedirs("model", exist_ok=True)
os.makedirs("vectorizer", exist_ok=True)

with open("model/nb_model.pkl", "wb") as f:
    pickle.dump(model, f)

with open("vectorizer/tfidf.pkl", "wb") as f:
    pickle.dump(vectorizer, f)

print("\n✅ Model and vectorizer saved successfully!")

# ----------------------------
# Quick sanity test
# ----------------------------
samples = [
    "Breaking: Aliens have invaded Lagos and shut down banks.",
    "The Nigerian Senate passed a new education bill today.",
    "Facebook launches new AI features to improve security.",
    "FUTMinna announces new academic calendar on its official website."
]

print("\n🔎 Sample Predictions:")
for sample in samples:
    vec = vectorizer.transform([sample])
    prediction = model.predict(vec)[0]
    print(f"Text: {sample}\nPrediction: {prediction}\n---")
