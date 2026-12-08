from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class Limits:
    cells: int = 1000
    source_bytes: int = 256 * 1024
    import_bytes: int = 16 * 1024**2
    output_bytes: int = 8 * 1024**2
    revision_output_bytes: int = 64 * 1024**2
    output_events: int = 10000
    artifact_bytes: int = 1024**3
    live_kernels: int = 2
    cell_timeout: int = 120
    startup_timeout: int = 30
    interrupt_grace: int = 5
    json_depth: int = 40
    json_items: int = 200000
    image_pixels: int = 16000000

    def __post_init__(self):
        ceilings = {"live_kernels": 4}
        for name, field in self.__dataclass_fields__.items():
            value = getattr(self, name)
            if type(value) is not int or not 1 <= value <= ceilings.get(name, field.default):
                raise ValueError(f"invalid limit: {name}")
