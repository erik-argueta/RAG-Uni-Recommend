"""Build normalized degree records from saved catalog HTML pages."""

from pathlib import Path

import scrapy

from univ_scraper.catalog_parsers import PARSERS, UNIVERSITIES, AcalogDegreeParser


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_INPUT_DIR = PROJECT_ROOT / "data" / "raw" / "degree_html"


class DegreeProgramsSpider(scrapy.Spider):
    name = "degree_programs"
    custom_settings = {
        "FEEDS": {
            str(PROJECT_ROOT / "data" / "raw" / "degree_programs.json"): {
                "format": "json",
                "overwrite": True,
                "encoding": "utf8",
            }
        }
    }

    def __init__(self, input_dir=str(DEFAULT_INPUT_DIR), university=None, **kwargs):
        super().__init__(**kwargs)
        self.input_dir = input_dir
        # Optional override for processing a single-school folder.
        self.university_override = university

    async def start(self):
        input_dir = Path(self.input_dir).expanduser()
        if not input_dir.is_absolute():
            input_dir = Path.cwd() / input_dir
        pages = sorted(input_dir.rglob("*.html"))
        if not pages:
            self.logger.warning("No HTML files found under %s", input_dir)

        for page in pages:
            relative = page.relative_to(input_dir)
            school_key = relative.parts[0].upper() if len(relative.parts) > 1 else page.parent.name.upper()
            parser = PARSERS.get(school_key)
            if parser is None:
                parser = AcalogDegreeParser()
                self.logger.warning(
                    "No catalog-specific parser registered for %s; trying the shared Acalog parser",
                    school_key,
                )

            university = self.university_override or UNIVERSITIES.get(
                school_key, page.parent.name.replace("_", " ").title()
            )
            yield scrapy.Request(
                page.as_uri(),
                callback=self.parse_program,
                cb_kwargs={"parser": parser, "university": university},
            )

    def parse_program(self, response, parser, university):
        record = parser.parse(response, university, self.logger)
        if record is not None:
            yield record
