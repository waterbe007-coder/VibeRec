import os

os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"

import json
import pickle
from collections import defaultdict

import keras
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.utils import class_weight

from viberec import settings
from viberec.fetchers.watch_log import fetch_watch_log

settings.ensure_dirs()


class ResizableEmbedding(keras.layers.Layer):
    def __init__(self, initial_num_items, embedding_dim):
        super().__init__()
        self.embedding_dim = embedding_dim
        self.initial_num_items = initial_num_items
        self.embedding_matrix = self.add_weight(
            shape=(initial_num_items, embedding_dim),
            initializer="random_normal",
            trainable=True,
            name="embedding_matrix",
        )

    def expand(self, new_num_items):
        current_size = self.embedding_matrix.shape[0]
        if new_num_items <= current_size:
            return
        additional_embeddings = tf.random.normal(
            [new_num_items - current_size, self.embedding_dim]
        )
        new_embedding_matrix = tf.concat(
            [self.embedding_matrix, additional_embeddings], axis=0
        )
        self.embedding_matrix.assign(new_embedding_matrix)

    def call(self, inputs):
        return tf.nn.embedding_lookup(self.embedding_matrix, inputs)


class AttentionLayer(keras.layers.Layer):
    def __init__(self, attention_dim):
        super().__init__()
        self.attention_dim = attention_dim

    def build(self, input_shape):
        self.W = self.add_weight(
            shape=(input_shape[-1], self.attention_dim),
            initializer="random_normal",
            trainable=True,
            name="attention_w",
        )
        self.V = self.add_weight(
            shape=(self.attention_dim, 1),
            initializer="random_normal",
            trainable=True,
            name="attention_v",
        )
        super().build(input_shape)

    def call(self, inputs):
        uit = tf.tensordot(inputs, self.W, axes=1)
        uit = tf.nn.tanh(uit)
        ait = tf.tensordot(uit, self.V, axes=1)
        attention_weights = tf.nn.softmax(ait, axis=1)
        weighted_input = attention_weights * inputs
        return tf.reduce_sum(weighted_input, axis=1)


class FeatureProcessor:
    def __init__(self):
        self.tag2idx = defaultdict(lambda: len(self.tag2idx))
        self.author2idx = defaultdict(lambda: len(self.author2idx))

    def calculate_quality_score(self, views, likes, favs):
        log_views = np.log(views + 1)
        alpha, beta, gamma = 0.4, 0.3, 0.3
        like_ratio = likes / log_views if log_views > 0 else 0
        fav_ratio = favs / log_views if log_views > 0 else 0
        score = alpha * like_ratio + beta * fav_ratio + gamma * log_views / 20
        return np.clip(score, 0, 1)

    def calculate_interest_score(self, progress, duration, is_liked, is_faved):
        progress_ratio = progress / duration if duration > 0 else 0
        interaction_score = float(is_liked) + float(is_faved)
        interest_score = max(interaction_score / 2, progress_ratio)
        return np.clip(interest_score, 0, 1)

    def process_video_features(self, video_data):
        tags = [self.tag2idx[tag] for tag in video_data["tag"]]
        author_idx = self.author2idx[video_data["author"]]
        quality_score = self.calculate_quality_score(
            video_data["view"], video_data["like"], video_data["favorite"]
        )
        interest_score = self.calculate_interest_score(
            video_data["progress"],
            video_data["duration"],
            video_data["isliked"],
            video_data["isfaved"],
        )
        label = 1 if interest_score > 0.5 else 0
        return {
            "tags": tags,
            "author": author_idx,
            "quality_score": quality_score,
            "label": label,
        }


class InterestNetwork(keras.Model):
    def __init__(self, num_tags, num_authors, embedding_dim):
        super().__init__()
        self.embedding_dim = embedding_dim
        self.tag_embedding = ResizableEmbedding(num_tags, embedding_dim)
        self.author_embedding = ResizableEmbedding(num_authors, embedding_dim)
        self.attention = AttentionLayer(attention_dim=embedding_dim)
        self.wide = keras.layers.Dense(1, name="wide_dense")
        self.deep_layer1 = keras.layers.Dense(64, activation="relu", name="deep_1")
        self.deep_layer2 = keras.layers.Dense(32, activation="relu", name="deep_2")
        self.deep_layer3 = keras.layers.Dense(16, activation="relu", name="deep_3")
        self.final_dense = keras.layers.Dense(1, activation="sigmoid", name="final")

    def build(self, input_shape=None):
        if input_shape is None:
            sample_tags = tf.zeros((1, 10), dtype=tf.int32)
            sample_author = tf.zeros((1,), dtype=tf.int32)
            sample_quality = tf.zeros((1,), dtype=tf.float32)
            self([sample_tags, sample_author, sample_quality])
        else:
            super().build(input_shape)

    def call(self, inputs):
        tags, author, quality_score = inputs
        tag_embeddings = self.tag_embedding(tags)
        author_embedding = self.author_embedding(author)
        author_embedding = tf.expand_dims(author_embedding, axis=1)
        combined_embedded = tf.concat([tag_embeddings, author_embedding], axis=1)
        content_features = self.attention(combined_embedded)
        quality_score = tf.expand_dims(tf.cast(quality_score, tf.float32), -1)
        wide_output = self.wide(quality_score)
        deep_features = tf.concat(
            [content_features, author_embedding[:, 0, :], quality_score], axis=1
        )
        deep_features = self.deep_layer1(deep_features)
        deep_features = self.deep_layer2(deep_features)
        deep_features = self.deep_layer3(deep_features)
        combined = tf.concat([wide_output, deep_features], axis=1)
        return self.final_dense(combined)


def load_and_process_data(file_path, processor, cookies=None):
    if file_path is not None:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = fetch_watch_log(cookies, 100)

    all_tags = []
    all_authors = []
    all_quality_scores = []
    all_labels = []
    max_tags = max(len(video["tag"]) for video in data)

    for video in data:
        processed_features = processor.process_video_features(video)
        tags = processed_features["tags"]
        tags = tags + [0] * (max_tags - len(tags))
        all_tags.append(tags)
        all_authors.append(processed_features["author"])
        all_quality_scores.append(processed_features["quality_score"])
        all_labels.append(processed_features["label"])

    processed_data = {
        "tags": np.array(all_tags, dtype=np.int32),
        "author": np.array(all_authors, dtype=np.int32),
        "quality_score": np.array(all_quality_scores, dtype=np.float32),
    }
    labels = np.array(all_labels, dtype=np.float32)
    return processed_data, labels, max_tags


def save_model_and_processor(model, processor):
    settings.ensure_dirs()
    model.save_weights(str(settings.MODEL_WEIGHTS))
    with open(settings.PROCESSOR_FILE, "wb") as f:
        pickle.dump(
            {
                "tag2idx": dict(processor.tag2idx),
                "author2idx": dict(processor.author2idx),
            },
            f,
        )


def load_model_and_processor():
    with open(settings.PROCESSOR_FILE, "rb") as f:
        data = pickle.load(f)

    processor = FeatureProcessor()
    processor.tag2idx = defaultdict(lambda: len(processor.tag2idx), data["tag2idx"])
    processor.author2idx = defaultdict(
        lambda: len(processor.author2idx), data["author2idx"]
    )

    embedding_dim = 32
    model = InterestNetwork(
        len(processor.tag2idx), len(processor.author2idx), embedding_dim
    )
    model.build()
    model.load_weights(str(settings.MODEL_WEIGHTS))
    return model, processor


def train_model(model, data, labels, optimizer, class_weights):
    dataset = tf.data.Dataset.from_tensor_slices(
        (
            {
                "tags": data["tags"],
                "author": data["author"],
                "quality_score": data["quality_score"],
            },
            labels,
        )
    )
    dataset = dataset.shuffle(buffer_size=1000).batch(32)
    batch_losses = []

    for features, batch_labels in dataset:
        with tf.GradientTape() as tape:
            predictions = model(
                [features["tags"], features["author"], features["quality_score"]]
            )
            loss = keras.losses.binary_crossentropy(
                batch_labels, tf.squeeze(predictions)
            )
            weights = tf.gather(
                [class_weights[0], class_weights[1]], tf.cast(batch_labels, tf.int32)
            )
            loss = tf.reduce_mean(loss * tf.cast(weights, tf.float32))

        gradients = tape.gradient(loss, model.trainable_variables)
        optimizer.apply_gradients(zip(gradients, model.trainable_variables))
        batch_losses.append(float(loss))

    return np.mean(batch_losses)


def evaluate_model(model, data, labels):
    predictions = (
        model([data["tags"], data["author"], data["quality_score"]]).numpy().flatten()
    )
    labels = labels.flatten()
    auc = roc_auc_score(labels, predictions)
    average_precision = average_precision_score(labels, predictions)
    k = min(10, len(predictions))
    indices = np.argsort(predictions)[-k:]
    top_k_labels = labels[indices]
    precision_at_k = np.sum(top_k_labels) / k
    recall_at_k = np.sum(top_k_labels) / np.sum(labels) if np.sum(labels) > 0 else 0
    return {
        "AUC-ROC": auc,
        "Average Precision": average_precision,
        "Precision@k": precision_at_k,
        "Recall@k": recall_at_k,
    }
