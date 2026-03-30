"""
Download Re-DocRED and convert it to plain text wiki files.

Run this once:
    python scripts/download_dataset.py

What it does:
    1. Downloads Re-DocRED from Hugging Face (~21MB)
    2. Converts train split docs to plain .txt files in data/raw/markdown/
    3. Saves ground truth entities+relations for evaluation later
"""

import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import json
from datasets import load_dataset


def convert_doc_to_wiki(doc: dict) -> dict:
    """Convert a Re-DocRED document to plain text wiki format."""
    # Flatten all sentences into readable prose
    text = " ".join([" ".join(sent) for sent in doc["sents"]])

    # Ground truth entities (vertexSet is a list of mention groups)
    entities = []
    for vertex in doc["vertexSet"]:
        if vertex:
            entities.append({
                "name":     vertex[0]["name"],
                "type":     vertex[0]["type"],  # PER, ORG, LOC, TIME, NUM, MISC
                "mentions": list({v["name"] for v in vertex}),
            })

    # Ground truth relations
    relations = []
    for label in doc.get("labels", []):
        h_idx = label["h"]
        t_idx = label["t"]
        if h_idx < len(doc["vertexSet"]) and t_idx < len(doc["vertexSet"]):
            h_name = doc["vertexSet"][h_idx][0]["name"]
            t_name = doc["vertexSet"][t_idx][0]["name"]
            relations.append({
                "head":               h_name,
                "tail":               t_name,
                "relation":           label["r"],
                "evidence_sentences": label.get("evidence", []),
            })

    return {
        "source":                  f"wiki_{doc['title'].replace(' ', '_').replace('/', '_')}",
        "title":                   doc["title"],
        "text":                    text,
        "ground_truth_entities":   entities,
        "ground_truth_relations":  relations,
    }


def main(num_docs: int = 100):
    print("Downloading Re-DocRED from Hugging Face...")
    dataset = load_dataset("tonytan48/Re-DocRED")

    print(f"\nDataset splits: {list(dataset.keys())}")
    for split in dataset:
        print(f"  {split}: {len(dataset[split])} documents")

    os.makedirs("data/raw/markdown",  exist_ok=True)
    os.makedirs("data/ground_truth",  exist_ok=True)
    os.makedirs("data/processed",     exist_ok=True)

    # Convert train split
    print(f"\nConverting first {num_docs} train documents...")
    converted = []

    for doc in list(dataset["train"])[:num_docs]:
        wiki_doc = convert_doc_to_wiki(doc)
        converted.append(wiki_doc)

        # Save each as a .txt file (plain wiki page)
        filepath = f"data/raw/markdown/{wiki_doc['source']}.txt"
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"# {wiki_doc['title']}\n\n{wiki_doc['text']}\n")

    # Save full converted data with ground truth for evaluation
    gt_path = "data/ground_truth/train_ground_truth.json"
    with open(gt_path, "w", encoding="utf-8") as f:
        json.dump(converted, f, indent=2, ensure_ascii=False)

    print(f"\n✓ Saved {len(converted)} wiki files → data/raw/markdown/")
    print(f"✓ Ground truth saved                → {gt_path}")

    # Print one example to show the structure
    ex = converted[0]
    print(f"\nExample document:")
    print(f"  Title     : {ex['title']}")
    print(f"  Text len  : {len(ex['text'])} chars")
    print(f"  Entities  : {len(ex['ground_truth_entities'])}")
    print(f"  Relations : {len(ex['ground_truth_relations'])}")
    print(f"\nFirst 3 entities:")
    for e in ex["ground_truth_entities"][:3]:
        print(f"  [{e['type']}] {e['name']}")
    print(f"\nFirst 3 relations:")
    for r in ex["ground_truth_relations"][:3]:
        print(f"  {r['head']} --[{r['relation']}]--> {r['tail']}")

    print("\nReady. Now run: python scripts/ingest_pipeline.py")


if __name__ == "__main__":
    main(num_docs=100)
