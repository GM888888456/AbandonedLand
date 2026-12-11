"""符咒系统：品质权重抽取、牌库、手牌管理。

对应原版：关卡内随机获得不同类型/品质的法术，需要手牌管理与合理释放。
所有随机抽取都接受注入的 random.Random(seed)，保证可复现、可测试。
"""
from __future__ import annotations

import random
from typing import Any, Optional

from .models import TalismanCard


def weighted_choice(rng: random.Random, weights: dict[str, float]) -> str:
    """按权重从 dict 中选一个 key（可注入 seed，可复现）。"""
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("权重总和必须为正")
    r = rng.random() * total
    acc = 0.0
    for key, w in weights.items():
        acc += w
        if r < acc:
            return key
    return next(reversed(weights))  # 浮点兜底：理论上不会到达


def draw_pool(
    rng: random.Random,
    talismans: list[dict[str, Any]],
    quality_weights: dict[str, float],
    n: int,
) -> list[dict[str, Any]]:
    """从符咒池按品质权重抽 n 张（有放回；对应原版"关卡内随机获得"）。"""
    by_quality: dict[str, list[dict[str, Any]]] = {}
    for t in talismans:
        by_quality.setdefault(t["quality"], []).append(t)
    drawn: list[dict[str, Any]] = []
    for _ in range(n):
        quality = weighted_choice(rng, quality_weights)
        candidates = by_quality.get(quality) or talismans  # 品质空时兜底
        drawn.append(rng.choice(candidates))
    return drawn


def build_deck(
    rng: random.Random,
    talismans: list[dict[str, Any]],
    quality_weights: dict[str, float],
    size: int,
    start_uid: int = 0,
) -> list[TalismanCard]:
    """构建一副关卡内符牌（抽 size 张并洗入牌库）。"""
    drawn = draw_pool(rng, talismans, quality_weights, size)
    deck = [
        TalismanCard(
            uid=start_uid + i,
            talisman_id=t["id"],
            name=t["name"],
            element=t["element"],
            quality=t["quality"],
            effect=dict(t["effect"]),
        )
        for i, t in enumerate(drawn)
    ]
    rng.shuffle(deck)
    return deck


class Hand:
    """手牌：上限、置入、打出。超出上限的抽牌由调用方处置（转入弃牌堆）。"""

    def __init__(self, limit: int):
        if limit <= 0:
            raise ValueError("手牌上限必须为正")
        self.limit = limit
        self.cards: list[TalismanCard] = []

    def can_add(self) -> bool:
        return len(self.cards) < self.limit

    def add(self, card: TalismanCard) -> bool:
        """置入手牌；已满则拒绝（返回 False），由调用方决定弃牌。"""
        if not self.can_add():
            return False
        self.cards.append(card)
        return True

    def pop(self, index: int) -> TalismanCard:
        return self.cards.pop(index)

    def names(self) -> list[str]:
        return [c.name for c in self.cards]

    def __len__(self) -> int:
        return len(self.cards)

    def __iter__(self):
        return iter(self.cards)


class Deck:
    """牌库：抽牌、弃牌回收（弃牌堆空则洗牌回收，保证长时间战斗不断牌）。"""

    def __init__(self, cards: list[TalismanCard]):
        self.draw_pile: list[TalismanCard] = list(cards)
        self.discard_pile: list[TalismanCard] = []

    def draw(self, rng: Optional[random.Random] = None) -> Optional[TalismanCard]:
        if not self.draw_pile:
            if not self.discard_pile:
                return None
            self.draw_pile = self.discard_pile
            self.discard_pile = []
            if rng is not None:
                rng.shuffle(self.draw_pile)
        return self.draw_pile.pop()

    def discard(self, card: TalismanCard) -> None:
        self.discard_pile.append(card)

    def __len__(self) -> int:
        return len(self.draw_pile) + len(self.discard_pile)