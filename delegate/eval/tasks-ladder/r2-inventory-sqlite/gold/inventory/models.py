from dataclasses import dataclass, field


@dataclass
class Item:
    sku: str
    name: str
    on_hand: int = 0
    reserved: dict = field(default_factory=dict)

    @property
    def available(self):
        return self.on_hand - sum(self.reserved.values())
