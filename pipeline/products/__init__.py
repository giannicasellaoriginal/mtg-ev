"""mtg-ev v0.5 engine: every MTGJSON sealed product, valued from its `contents` tree (schema 3).

- world.py       the global index (AllPrintings + AllPricesToday, loaded once) and sealed-product prices
- model.py       finishes, prices (DECISIONS 52/69/70), pack models and the recursive contents evaluator
- montecarlo.py  vectorised simulation of products with random parts
- product.py     one product -> the schema 3 document, with quarantine reasons
"""
