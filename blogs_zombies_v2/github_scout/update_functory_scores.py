#!/usr/bin/env python3
"""Script pour recalculer les scores Functory Fit pour tous les repos existants."""

import sqlite3
import json
import sys
sys.path.insert(0, '.')

from config import API_CATEGORIES, FUNCTORY_FIT_CRITERIA, FUNCTORY_FIT_BONUSES, FUNCTORY_FIT_PENALTIES


def calculate_functory_fit(name, description, topics, complexity='medium', has_examples=False, api_categories=None):
    """Calcule le score Functory Fit pour un repo."""
    score = 0.0
    if api_categories is None:
        api_categories = []

    combined_text = (name + ' ' + description + ' ' + ' '.join(topics)).lower()

    # Calculer le score pour chaque critère
    for criterion_id, criterion in FUNCTORY_FIT_CRITERIA.items():
        weight = criterion['weight']
        keywords = criterion['keywords']
        matches = sum(1 for kw in keywords if kw in combined_text)
        if matches > 0:
            match_multiplier = min(0.3 + (matches - 1) * 0.2, 1.0)
            score += weight * match_multiplier

    # Bonus par catégorie
    for cat_id in api_categories:
        bonus_key = 'category_' + cat_id
        if bonus_key in FUNCTORY_FIT_BONUSES:
            score += FUNCTORY_FIT_BONUSES[bonus_key]

    # Bonus complexité faible
    if complexity == 'low':
        score += FUNCTORY_FIT_BONUSES.get('low_complexity', 0)

    # Bonus exemples
    if has_examples:
        score += FUNCTORY_FIT_BONUSES.get('has_examples', 0)

    # Pénalités
    penalty_keywords = {
        'framework': ['framework', 'full-stack', 'boilerplate'],
        'platform': ['platform', 'suite', 'ecosystem'],
        'infrastructure': ['infrastructure', 'infra', 'iaac'],
        'database': ['database', 'orm', 'migration'],
        'server': ['server', 'webserver', 'http-server'],
        'daemon': ['daemon', 'service', 'background'],
        'service_long_running': ['continuous', 'persistent', 'long-running']
    }

    for penalty_key, keywords in penalty_keywords.items():
        if any(kw in combined_text for kw in keywords):
            score += FUNCTORY_FIT_PENALTIES.get(penalty_key, 0)

    if complexity == 'high':
        score += FUNCTORY_FIT_PENALTIES.get('high_complexity', 0)

    return max(0.0, min(100.0, score))


def main():
    # Connect and update
    conn = sqlite3.connect('data/repos.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute('SELECT id, name, description, topics, complexity_estimate, has_examples, api_categories FROM repos')
    rows = cursor.fetchall()

    updated = 0
    for row in rows:
        try:
            topics = json.loads(row['topics']) if row['topics'] else []
        except:
            topics = []
        try:
            api_categories = json.loads(row['api_categories']) if row['api_categories'] else []
        except:
            api_categories = []

        score = calculate_functory_fit(
            row['name'] or '',
            row['description'] or '',
            topics,
            row['complexity_estimate'] or 'medium',
            bool(row['has_examples']),
            api_categories
        )

        cursor.execute('UPDATE repos SET functory_fit_score = ? WHERE id = ?', (score, row['id']))
        updated += 1
        print(f"Updated {row['name']}: Functory Fit = {score:.1f}")

    conn.commit()
    conn.close()
    print(f"\nTotal repos updated: {updated}")


if __name__ == '__main__':
    main()
