"""Catalog-specific parsing rules that normalize to the degree JSON schema."""

import re
import unicodedata


def slugify(value):
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()


class AcalogDegreeParser:
    """Shared parser for catalogs that use Acalog program pages."""

    def parse_title(self, response):
        title = response.css("#acalog-page-title::text").get()
        if not title:
            title = response.css("title::text").get(default="")
            title = re.sub(r"^Program:\s*", "", title)
            title = re.sub(r"\s*-\s*[^-]+$", "", title)
        title = " ".join(title.split())
        match = re.match(
            r"^(.*?),\s*B\.S\.(?:\s*:\s*\d+\s*units?)?\s*$", title, re.I
        )
        return (match.group(1).strip(), title) if match else (None, title)

    def parse(self, response, university, logger):
        major, title = self.parse_title(response)
        if not major or "concentration" in title.casefold():
            return None

        catalog_name = " ".join(response.css("#acalog-catalog-name::text").getall()).strip()
        year_match = re.search(r"(\d{4}-\d{4})", catalog_name)
        catalog_year = year_match.group(1) if year_match else None

        total_units = self.parse_total_units(response, title)
        concentrations = self.parse_concentrations(response, major)
        core_courses, elective_courses, parsed_count = self.parse_courses(response)
        source_url = response.xpath(
            '//comment()[contains(., "saved from url=")]/text()'
        ).re_first(r"saved from url=\(\d+\)(https?://[^\s]+)")

        record = {
            "id": f"{slugify(university)}-bs-{slugify(major)}-{catalog_year or 'unknown'}",
            "record_type": "degree_program",
            "university": university,
            "major": major,
            "degree": "Bachelor of Science",
            "catalog_year": catalog_year,
            "total_units": total_units,
            "core_courses": core_courses,
            "elective_courses": elective_courses,
            "concentrations": concentrations,
            "source_url": source_url,
        }

        if total_units is None:
            logger.warning("Could not find total units for %s", title)
        if parsed_count == 0:
            logger.warning("No courses parsed for %s", title)
        if not source_url:
            logger.warning("No original source URL found for %s", title)
        return record

    def parse_total_units(self, response, title):
        title_match = re.search(r"B\.S\.(?:\s*:\s*|\s+)(\d+)\s*units?\b", title, re.I)
        if title_match:
            return int(title_match.group(1))
        for heading in response.xpath("//h2 | //h3 | //h4 | //h5 | //h6"):
            text = " ".join(heading.xpath(".//text()").getall())
            match = re.search(r"total\s*\((\d+)\s*units?\)", text, re.I)
            if match:
                return int(match.group(1))
        return None

    def parse_concentrations(self, response, major):
        results = []
        headings = response.xpath(
            '//*[self::h2 or self::h3 or self::h4 or self::h5 or self::h6]'
            '[contains(translate(normalize-space(string(.)), '
            '"ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "concentration")]'
        )
        for heading in headings:
            for link in heading.xpath("following-sibling::ul[1]//a"):
                name = " ".join(link.xpath(".//text()").getall())
                name = " ".join(name.replace("\xa0", " ").split())
                name = re.sub(rf"^{re.escape(major)}\s*,?\s*B\.S\.\s*,?\s*", "", name, flags=re.I)
                name = re.sub(r"\s+Concentration$", "", name, flags=re.I)
                if name and name not in results:
                    results.append(name)
        return results

    def parse_courses(self, response):
        core, electives = [], []
        parsed_count = 0
        course_pattern = re.compile(
            r"^([A-Z]{2,6}\s+\d{3,4}[A-Z]?)\s*[-–]\s*(.+?)"
            r"\s*(?:\(\s*\d+(?:\s*[-–]\s*\d+)?\s*\))?$"
        )
        for link in response.css("li.acalog-course a"):
            text = " ".join(link.xpath(".//text()").getall())
            text = " ".join(text.replace("\xa0", " ").split())
            if not text:
                text = re.sub(
                    r"^View course details for\s*", "", link.attrib.get("aria-label", "")
                ).strip()
            match = course_pattern.match(text)
            if not match:
                continue
            parsed_count += 1
            heading = link.xpath(
                "preceding::*[self::h2 or self::h3 or self::h4 or self::h5 or self::h6][1]"
            )
            section = " ".join(heading.xpath(".//text()").getall()).casefold()
            target = electives if "elective" in section else core
            course = f"{match.group(1)} - {match.group(2).strip()}"
            if course not in target:
                target.append(course)
        return core, electives, parsed_count


class CSUFCatalogParser(AcalogDegreeParser):
    """CSUF title format: ``Major, B.S.``."""


class CPPCatalogParser(AcalogDegreeParser):
    """CPP title format can append units: ``Major, B.S.: 125 units``."""


PARSERS = {
    "CSUF": CSUFCatalogParser(),
    "CPP": CPPCatalogParser(),
}

UNIVERSITIES = {
    "CSUF": "California State University, Fullerton",
    "CPP": "California State Polytechnic University, Pomona",
}
