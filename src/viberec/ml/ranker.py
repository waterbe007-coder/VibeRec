import os

import keras
import matplotlib.pyplot as plt
import numpy as np
from sklearn.utils import class_weight

from viberec import settings
from viberec.fetchers.home_feed import fetch_home_feed
from viberec.fetchers.trending import fetch_trending
from viberec.ml.network import (
    FeatureProcessor,
    InterestNetwork,
    evaluate_model,
    load_and_process_data,
    save_model_and_processor,
    train_model,
)


class VideoRanker:
    def __init__(self, cookies):
        self.cookies = cookies
        self.pool_trending = []
        self.pool_discover = []

        self.processor = FeatureProcessor()
        self.processed_data, self.labels, self.max_tags = load_and_process_data(
            str(settings.WATCH_LOG_CACHE), self.processor
        )
        present_classes = np.unique(self.labels)
        self.class_weights_array = class_weight.compute_class_weight(
            class_weight="balanced", classes=present_classes, y=self.labels
        )
        self.class_weights_dict = {
            int(cls): weight
            for cls, weight in zip(present_classes, self.class_weights_array)
        }
        self.class_weights_dict.setdefault(0, 1.0)
        self.class_weights_dict.setdefault(1, 1.0)
        print(f"样本权重: {self.class_weights_dict}")

        self.num_tags = len(self.processor.tag2idx)
        self.num_authors = len(self.processor.author2idx)
        self.embedding_dim = 32

        self.model = InterestNetwork(
            self.num_tags, self.num_authors, self.embedding_dim
        )
        self.optimizer = keras.optimizers.Adam(learning_rate=0.001)

        num_epochs = 12
        best_loss = float("inf")
        losses = []
        auc_roc = []
        avg_precision = []
        precision_at_k = []
        recall_at_k = []

        for epoch in range(num_epochs):
            print(f"\nEpoch {epoch + 1}/{num_epochs}")
            loss = train_model(
                self.model,
                self.processed_data,
                self.labels,
                self.optimizer,
                self.class_weights_dict,
            )
            losses.append(loss)
            print(f"Epoch {epoch + 1}, Average Loss: {loss}")

            metrics = evaluate_model(self.model, self.processed_data, self.labels)
            print(f"本轮指标: {metrics}")

            auc_roc.append(metrics["AUC-ROC"])
            avg_precision.append(metrics["Average Precision"])
            precision_at_k.append(metrics["Precision@k"])
            recall_at_k.append(metrics["Recall@k"])

            if loss < best_loss:
                best_loss = loss
                print(f"在 epoch {epoch + 1} 保存最佳模型")
                save_model_and_processor(self.model, self.processor)

        plt.figure(figsize=(10, 6))
        plt.plot(range(1, len(losses) + 1), losses, "b-", label="Training Loss")
        plt.plot(range(1, len(auc_roc) + 1), auc_roc, "r-", label="AUC-ROC")
        plt.plot(
            range(1, len(avg_precision) + 1),
            avg_precision,
            "g-",
            label="Average Precision",
        )
        plt.plot(
            range(1, len(precision_at_k) + 1),
            precision_at_k,
            "y-",
            label="Precision@k",
        )
        plt.plot(range(1, len(recall_at_k) + 1), recall_at_k, "c-", label="Recall@k")
        plt.title("Training Metrics")
        plt.xlabel("Epoch")
        plt.ylabel("Loss")
        plt.legend()
        plt.grid(True)
        plt.savefig(settings.METRICS_CHART)
        plt.close()

    def expand_pool(self, pool_kind, video_cnt):
        if pool_kind == "hot":
            data = fetch_trending(self.cookies, video_cnt) or []
            self.pool_trending += data
        elif pool_kind == "discover":
            data = fetch_home_feed(self.cookies, video_cnt) or []
            self.pool_discover += data

    def suggest(self, pool_kind, video_cnt=1):
        pool = (
            self.pool_trending if pool_kind == "hot" else self.pool_discover
        )

        if video_cnt > len(pool):
            self.expand_pool(pool_kind, video_cnt * 3 - len(pool))

        processed_videos = []
        for video in pool:
            valid_tags = [
                tag for tag in video["tag"] if tag in self.processor.tag2idx
            ]
            if valid_tags:
                processed_videos.append({**video, "tag": valid_tags})

        print(f"候选视频 {len(processed_videos)} 条（含有效标签）")
        if not processed_videos:
            return []

        video_info = []
        all_tags = []
        all_authors = []
        all_quality_scores = []

        for video in processed_videos:
            tags = [self.processor.tag2idx[tag] for tag in video["tag"]]
            tags = tags + [0] * (self.max_tags - len(tags))
            author_idx = (
                self.processor.author2idx[video["author"]]
                if video["author"] in self.processor.author2idx
                else 0
            )
            quality_score = self.processor.calculate_quality_score(
                video["view"], video["like"], video["favorite"]
            )
            all_tags.append(tags)
            all_authors.append(author_idx)
            all_quality_scores.append(quality_score)
            video_info.append(video)

        processed_data = {
            "tags": np.array(all_tags, dtype=np.int32),
            "author": np.array(all_authors, dtype=np.int32),
            "quality_score": np.array(all_quality_scores, dtype=np.float32),
        }
        predictions = (
            self.model(
                [
                    processed_data["tags"],
                    processed_data["author"],
                    processed_data["quality_score"],
                ]
            )
            .numpy()
            .flatten()
        )

        results = [
            {**video_info[i], "rating": float(pred)}
            for i, pred in enumerate(predictions)
        ]
        results.sort(key=lambda x: x["rating"], reverse=True)
        return results[:video_cnt]


if __name__ == "__main__":
    with open(settings.SESSION_FILE, "r", encoding="utf-8") as file:
        cookies = file.read().strip()
    ranker = VideoRanker(cookies)
    print(ranker.suggest("hot", 5))
