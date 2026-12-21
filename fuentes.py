"""Fuentes RSS de noticias de IA y el peso de reputación de cada una (0-1).

Agregá o quitá fuentes acá. El peso influye en el componente "fuente" del score.
"""

FUENTES = [
    # nombre, url del feed, peso, idioma
    ("MIT Technology Review", "https://www.technologyreview.com/topic/artificial-intelligence/feed", 1.0, "en"),
    ("The Verge", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml", 0.9, "en"),
    ("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/", 0.9, "en"),
    ("Ars Technica", "https://arstechnica.com/ai/feed/", 0.9, "en"),
    ("Wired", "https://www.wired.com/feed/tag/ai/latest/rss", 0.85, "en"),
    ("VentureBeat", "https://venturebeat.com/category/ai/feed/", 0.8, "en"),
    ("OpenAI", "https://openai.com/news/rss.xml", 0.95, "en"),
    ("Google", "https://blog.google/technology/ai/rss/", 0.9, "en"),
    ("Hugging Face", "https://huggingface.co/blog/feed.xml", 0.75, "en"),
    ("Xataka", "https://www.xataka.com/tag/inteligencia-artificial/rss2.xml", 0.7, "es"),
    # Agregadores: sirven sobre todo para medir cuántos medios cubren una misma historia.
    ("Google News (EN)", "https://news.google.com/rss/search?q=artificial+intelligence+when:1d&hl=en-US&gl=US&ceid=US:en", 0.6, "en"),
    ("Google News (ES)", "https://news.google.com/rss/search?q=inteligencia+artificial+when:1d&hl=es-419&gl=AR&ceid=AR:es-419", 0.6, "es"),
]

# Peso de medios conocidos que aparecen dentro de Google News.
PESO_MEDIOS = {
    "reuters": 1.0, "bloomberg": 1.0, "the new york times": 1.0, "financial times": 1.0,
    "the wall street journal": 1.0, "associated press": 0.95, "ap news": 0.95, "bbc": 0.95,
    "the guardian": 0.9, "cnbc": 0.85, "the verge": 0.9, "techcrunch": 0.9, "wired": 0.85,
    "mit technology review": 1.0, "ars technica": 0.9, "axios": 0.85, "the information": 0.95,
    "el país": 0.9, "infobae": 0.75, "la nación": 0.8, "clarín": 0.75, "el mundo": 0.8,
    "xataka": 0.7, "genbeta": 0.65,
}
