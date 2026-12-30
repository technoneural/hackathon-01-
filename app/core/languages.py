from dataclasses import dataclass


@dataclass(frozen=True)
class LanguageSpec:
    code: str
    name_en: str
    native_name: str
    enabled: bool
    instruction: str


# Architecture for Hindi & English initially, extensible to regional Indian languages.
LANGUAGE_REGISTRY: dict[str, LanguageSpec] = {
    "hi": LanguageSpec(
        code="hi",
        name_en="Hindi",
        native_name="हिन्दी",
        enabled=True,
        instruction="Respond in simple, polite, everyday Hindi (Devanagari or easy Hinglish where helpful for blue-collar workers).",
    ),
    "en": LanguageSpec(
        code="en",
        name_en="English",
        native_name="English",
        enabled=True,
        instruction="Respond in clear, simple, accessible Indian English.",
    ),
    # Future regional languages (disabled until enabled & localized)
    "mr": LanguageSpec(
        code="mr",
        name_en="Marathi",
        native_name="मराठी",
        enabled=False,
        instruction="Respond in simple everyday Marathi.",
    ),
    "ta": LanguageSpec(
        code="ta",
        name_en="Tamil",
        native_name="தமிழ்",
        enabled=False,
        instruction="Respond in simple everyday Tamil.",
    ),
    "te": LanguageSpec(
        code="te",
        name_en="Telugu",
        native_name="తెలుగు",
        enabled=False,
        instruction="Respond in simple everyday Telugu.",
    ),
    "bn": LanguageSpec(
        code="bn",
        name_en="Bengali",
        native_name="বাংলা",
        enabled=False,
        instruction="Respond in simple everyday Bengali.",
    ),
}


def get_language_spec(code: str) -> LanguageSpec:
    spec = LANGUAGE_REGISTRY.get(code)
    if not spec or not spec.enabled:
        raise ValueError(
            f"Language '{code}' is not currently enabled. Active languages: "
            + ", ".join(k for k, v in LANGUAGE_REGISTRY.items() if v.enabled)
        )
    return spec


def list_languages() -> list[dict]:
    return [
        {
            "code": spec.code,
            "name_en": spec.name_en,
            "native_name": spec.native_name,
            "enabled": spec.enabled,
        }
        for spec in LANGUAGE_REGISTRY.values()
    ]
