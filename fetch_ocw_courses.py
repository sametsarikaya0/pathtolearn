import json
import re
import requests

API_URL = "https://api.learn.mit.edu/api/v1/learning_resources/"
VIDEO_URL_PATTERN = re.compile(
    r"https?://(?:www\.)?(?:youtube\.com/watch\?v=[\w-]+|youtu\.be/[\w-]+|ocw\.mit\.edu/[^\s\"'<>]*(?:video|lecture|media)[^\s\"'<>]*)",
    re.IGNORECASE,
)


def clean_html(text):
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


def extract_video_url(item):
    for key in ("video_url", "stream_url", "download_url"):
        val = item.get(key)
        if isinstance(val, str) and val.startswith("http"):
            return val

    for run in item.get("runs") or []:
        for key in ("video_url", "url", "delivery_url"):
            val = run.get(key)
            if isinstance(val, str) and (
                "video" in val.lower()
                or "youtube" in val.lower()
                or "youtu.be" in val.lower()
            ):
                return val

    serialized = json.dumps(item, ensure_ascii=False)
    match = VIDEO_URL_PATTERN.search(serialized)
    if match:
        return match.group(0)

    base_url = (item.get("url") or "").strip()
    if base_url:
        if "ocw.mit.edu/courses/" in base_url:
            return base_url.rstrip("/") + "/video_galleries/video-lectures/"
        return base_url

    return ""


def fetch_all_ocw_courses():
    courses = []
    params = {
        "platform": "ocw",
        "resource_type": "course",
        "limit": 100,
        "offset": 0,
    }
    next_url = API_URL

    print("MIT Learn API üzerinden tüm OCW dersleri çekiliyor...")
    while next_url:
        next_url = next_url.replace("http://", "https://")
        resp = requests.get(
            next_url,
            params=params if next_url == API_URL else None,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()

        courses.extend(data.get("results", []))
        next_url = data.get("next")
        print(f"Çekilen ders sayısı: {len(courses)}", end="\r")

    print(f"\nToplam {len(courses)} ders alındı. JSON formatına dönüştürülüyor...")
    return courses


def transform_course(item, index):
    course_numbers = item.get("course", {}).get("course_numbers", [])
    codes = [c.get("value", "") for c in course_numbers if c.get("value")]
    code = "/".join(codes) if codes else "N/A"

    departments = item.get("departments", [])
    department = ", ".join(d.get("name", "") for d in departments if d.get("name")) or "MIT"

    runs = item.get("runs", [])
    instructors = []
    levels = []
    semester = ""

    if runs:
        latest_run = runs[0]
        instructors = [
            inst.get("full_name", "").strip()
            for inst in latest_run.get("instructors", [])
            if inst.get("full_name")
        ]
        levels = [
            lvl.get("name", "").strip()
            for lvl in latest_run.get("level", [])
            if lvl.get("name")
        ]
        sem = latest_run.get("semester") or ""
        year = latest_run.get("year") or ""
        semester = f"{sem} {year}".strip()

    course_url = (item.get("url") or "").strip()
    video_url = extract_video_url(item)

    return {
        "id": f"MIT-{index:04d}",
        "code": code,
        "title": item.get("title", "").strip(),
        "url": course_url,
        "video_url": video_url,
        "instructor": ", ".join(instructors) if instructors else "MIT Faculty",
        "institution": "Massachusetts Institute of Technology (MIT)",
        "department": department,
        "level": ", ".join(levels) if levels else "Undergraduate",
        "semester": semester,
        "description": clean_html(item.get("description", "")),
    }


def main():
    raw_courses = fetch_all_ocw_courses()
    formatted = [transform_course(item, i) for i, item in enumerate(raw_courses, start=1)]

    output_file = "public/mit_ocw_all_courses.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(formatted, f, ensure_ascii=False, indent=2)

    print(f"Tamamlandı! {len(formatted)} ders '{output_file}' dosyasına kaydedildi.")


if __name__ == "__main__":
    main()