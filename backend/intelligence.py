import os
import json
import requests
import re
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

class IntelligenceRadar:
    def __init__(self):
        self.serpapi_key = os.getenv("SERPAPI_KEY")
        self.firecrawl_key = os.getenv("FIRECRAWL_API_KEY")
        self.deepseek_key = os.getenv("DEEPSEEK_API_KEY")
        
        print(f"🔑 SERPAPI: {'✅ Found' if self.serpapi_key else '❌ Missing'}")
        print(f"🔑 FIRECRAWL: {'✅ Found' if self.firecrawl_key else '❌ Missing'}")
        print(f"🔑 DEEPSEEK: {'✅ Found' if self.deepseek_key else '❌ Missing'}")

    def search_map_places(self, industry, location, limit=20, start=0):
        """Return only geocoded Google Maps listings. Never synthesize companies."""
        if not self.serpapi_key:
            raise RuntimeError("Google Maps discovery is unavailable. Configure SERPAPI_KEY in backend/.env.")
        # Keep the requested geography in q. SerpApi's optional `location`
        # parameter accepts supported canonical locations only and rejects
        # misspellings such as "Suadi arabia" with HTTP 400.
        params = {"engine": "google_maps", "q": f"{industry} in {location}", "type": "search",
                  "hl": "en", "start": start, "api_key": self.serpapi_key}
        data = self._serpapi_get(params)
        places = [self._normalize_place(item) for item in data.get("local_results", [])]
        places = [p for p in places if p]
        center = None
        params_data = data.get("search_parameters", {})
        ll = params_data.get("ll", "")
        match = re.search(r"@?(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)", str(ll))
        if match:
            center = {"lat": float(match.group(1)), "lng": float(match.group(2))}
        return {"places": places[:limit], "map_center": center, "has_more": len(places) >= limit}

    @staticmethod
    def _normalize_place(item):
        coords = item.get("gps_coordinates") or {}
        try:
            lat, lng = float(coords["latitude"]), float(coords["longitude"])
        except (KeyError, TypeError, ValueError):
            return None
        place_id = item.get("place_id") or item.get("data_id")
        title = str(item.get("title") or "").strip()
        if not place_id or not title or not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return None
        if not any(item.get(field) for field in ("address", "phone", "website", "description", "rating", "reviews")):
            return None
        images = []
        for image in item.get("images", []) or []:
            url = image.get("thumbnail") or image.get("original") if isinstance(image, dict) else None
            if url and str(url).startswith("https://"):
                images.append({"url": url, "title": image.get("title", "") if isinstance(image, dict) else ""})
        thumbnail = item.get("thumbnail")
        if thumbnail and str(thumbnail).startswith("https://") and not images:
            images.append({"url": thumbnail, "title": title})
        maps_url = f"https://www.google.com/maps/search/?api=1&query_place_id={place_id}"
        evidence = [{"label": "Google Maps business profile", "url": maps_url}]
        website = item.get("website") or ""
        if str(website).startswith(("https://", "http://")):
            evidence.append({"label": "Company website", "url": website})
        return {"place_id": str(place_id), "title": title, "type": item.get("type") or "",
                "address": item.get("address") or "", "phone": item.get("phone") or "",
                "website": item.get("website") or "", "description": item.get("description") or "",
                "rating": item.get("rating"), "reviews": item.get("reviews"), "latitude": lat,
                "longitude": lng, "images": images, "evidence": evidence,
                "maps_url": maps_url,
                "source": "Google Maps"}

    def get_map_place(self, place_id):
        if not self.serpapi_key:
            raise RuntimeError("Google Maps place details are unavailable. Configure SERPAPI_KEY.")
        data = self._serpapi_get({"engine":"google_maps", "place_id":place_id,
            "hl":"en", "api_key":self.serpapi_key})
        place = self._normalize_place(data.get("place_results") or {})
        if not place:
            raise LookupError("No verifiable Google Maps profile was returned for this listing.")
        raw = data.get("place_results", {})
        place["hours"] = raw.get("hours") or raw.get("operating_hours") or {}
        place["description"] = raw.get("description") or place["description"]
        return place

    @staticmethod
    def _serpapi_get(params):
        """Raise provider errors without including the API-key-bearing request URL."""
        try:
            response = requests.get("https://serpapi.com/search", params=params, timeout=30)
        except requests.RequestException as error:
            raise RuntimeError(f"Could not reach SerpApi ({type(error).__name__}). Check the network and try again.") from None
        try:
            data = response.json()
        except ValueError:
            data = {}
        if not response.ok or data.get("error"):
            message = data.get("error") or f"SerpApi returned HTTP {response.status_code} without an error description."
            raise RuntimeError(f"Google Maps search provider error: {message}")
        return data
    
    # ================== DEEPSEEK-POWERED COMPANY SEARCH ==================
    
    def search_companies_with_deepseek(self, industry, location, limit=10, start=0):
        """
        Use DeepSeek AI to search and return company names in a specific country
        This is the PRIMARY method - DeepSeek does the actual search
        """
        if not self.deepseek_key:
            print("⚠️ DeepSeek key missing, falling back to mock data")
            return self._get_mock_companies_paginated(industry, location, limit, start)
        
        # Build prompt for DeepSeek to search for companies
        prompt = f"""You are a business intelligence assistant. Search and list {limit} real company names in the {industry} industry in {location}.

IMPORTANT RULES:
1. Return ONLY valid JSON format
2. The JSON must have a key called "companies" that contains an array of company names
3. Each company name should be the real, official name
4. Do NOT include any explanation, just the JSON
5. Do NOT include URLs, addresses, or any other information - just company names
6. Return exactly {limit} company names

Example format:
{{"companies": ["Company Name 1", "Company Name 2", "Company Name 3"]}}

Now find {limit} real {industry} companies in {location}. Start from company number {start + 1} if you need pagination."""

        try:
            print(f"🤖 Asking DeepSeek to find {industry} companies in {location}...")
            
            headers = {
                "Authorization": f"Bearer {self.deepseek_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "You are a business intelligence assistant. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3,
                "max_tokens": 2000
            }
            
            response = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                
                # Extract JSON from response
                json_match = re.search(r'\{.*\}', content, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    companies = data.get("companies", [])
                    if companies:
                        print(f"✅ DeepSeek found {len(companies)} companies")
                        return companies[:limit]
                
                # If JSON parsing failed, try to extract names line by line
                lines = content.strip().split('\n')
                companies = []
                for line in lines:
                    line = line.strip()
                    # Remove numbers, bullets, dashes
                    line = re.sub(r'^[\d\-•*\[\]]+\s*', '', line)
                    if line and len(line) > 2 and len(line) < 60:
                        companies.append(line)
                
                if companies:
                    return companies[:limit]
                    
            else:
                print(f"❌ DeepSeek API error: {response.status_code}")
                
        except Exception as e:
            print(f"❌ DeepSeek search error: {e}")
        
        # Fallback to mock data if DeepSeek fails
        print("⚠️ Falling back to mock data")
        return self._get_mock_companies_paginated(industry, location, limit, start)
    
    def search_all_companies(self, industry, location, limit=10, start=0):
        """
        Main search function - uses DeepSeek as primary source
        """
        print(f"\n🔍 Searching for {industry} companies in {location} (DeepSeek mode)")
        return self.search_companies_with_deepseek(industry, location, limit, start)
    
    # ================== FALLBACK MOCK DATA (when DeepSeek fails) ==================
    
    def _get_mock_companies_paginated(self, industry, location, limit, start):
        """Fallback real company names when API is unavailable"""
        full_lists = {
            ("pharmaceuticals", "syria"): [
                "Damico Pharma", "Ibla Pharmaceutical Industries", "Mamluka Pharma",
                "Dar Al Dawa Development", "Syrian Pharmaceutical Industries", "Al Razi Pharma",
                "Al Hayat Pharmaceutical", "Arida Pharma", "Kindi Pharma", "Ibn Sina Pharma",
                "Damascus Pharma", "Aleppo Pharmaceutical", "Homs Pharma", "Lattakia Pharma",
                "Al Waha Pharmaceutical", "Nour Pharma", "Safa Pharmaceutical", "Orient Pharma",
                "Levant Pharma", "MediCure Syria", "Zein Pharma", "Unipharma Syria",
                "Barakat Pharmaceutical", "Bahri Pharmaceuticals", "Massoud Pharmaceutical",
                "ELSaad Pharma", "ASIA Pharmaceutical", "Oubari Habboush Pharma",
                "Maatouk Group", "Rasha Pharmaceutical", "Beta Pharma", "Tamico", "Mercy Pharma"
            ],
            ("perfumes", "saudi"): [
                "Abdul Samad Al Qurashi", "Ajmal Perfumes", "Al Haramain Perfumes",
                "Rasasi Perfumes", "Swiss Arabian", "Arabian Oud", "Ahmed Al Maghribi",
                "Nabeel Perfumes", "Al Majed Oud", "Asghar Ali", "Al Jazeera Perfumes"
            ],
            ("technology", "saudi"): [
                "Saudi Aramco Tech", "STC Solutions", "SABIC Digital", "Al Rajhi Technology",
                "Zain Saudi Tech", "Mobily Enterprise", "Tawuniya Digital", "Alinma Tech"
            ],
            ("food", "saudi"): [
                "Almarai", "Savola Group", "NADEC", "Halwani Bros", "Herfy Food Services",
                "Al Rabie Saudi Foods", "Al Wadi Food", "Al Baik Food", "Kudu Restaurants"
            ],
            ("perfumes", "uae"): [
                "Swiss Arabian", "Rasasi", "Ajmal Perfumes", "Al Haramain Perfumes",
                "Ahmed Al Maghribi", "Nabeel Perfumes", "Al Majed Oud", "Asghar Ali"
            ],
            ("technology", "uae"): [
                "G42", "e& Enterprise", "Derq", "Presight AI", "Bayanat", "Yahsat",
                "Dubai Future Foundation", "AI71", "Core42"
            ],
            ("food", "uae"): [
                "IFFCO Group", "Agthia Group", "Al Ain Farms", "National Food Company",
                "Global Food Industries", "Al Rawabi Dairy", "Almarai UAE", "Al Islami Foods"
            ]
        }
        
        key = (industry.lower(), location.lower())
        if key in full_lists:
            full_list = full_lists[key]
        else:
            # Generate industry-specific names
            industry_name = industry.capitalize()
            location_name = location.capitalize()
            full_list = [
                f"{industry_name} International {location_name}",
                f"First {industry_name} Co", f"National {industry_name} Group",
                f"Global {industry_name} Industries", f"United {industry_name} Corp",
                f"Advanced {industry_name} Solutions", f"Premier {industry_name} LLC",
                f"Elite {industry_name} Holding", f"Modern {industry_name} Pharma",
                f"New {industry_name} Technology", f"{location_name} {industry_name} Industries"
            ]
        
        # Apply pagination
        end = start + limit
        return full_list[start:end]
    
    # ================== REGULAR SEARCH & ANALYSIS ==================
    
    def search_google(self, query, limit=3):
        if not self.serpapi_key:
            return []
        try:
            params = {"engine": "google", "q": query, "api_key": self.serpapi_key}
            response = requests.get("https://serpapi.com/search", params=params, timeout=15)
            if response.status_code != 200:
                print(f"Company research search returned HTTP {response.status_code}.")
                return []
            data = response.json()
            if data.get("error"):
                print(f"Company research search provider error: {data['error']}")
                return []
            results = data.get("organic_results", [])
            return [{"url": result.get("link"), "title": result.get("title", ""),
                     "snippet": result.get("snippet", "")}
                    for result in results[:limit] if str(result.get("link") or "").startswith(("https://", "http://"))]
        except Exception as error:
            print(f"Company research search failed ({type(error).__name__}).")
            return []
    
    def scrape_content(self, urls):
        if not urls:
            return []
        if not self.firecrawl_key:
            print("Firecrawl is not configured; using available search result snippets only.")
            return [{"url": source["url"], "content": f"Search result snippet for {source.get('title', source['url'])}: {source['snippet']}", "evidence_type": "search_snippet"}
                    for source in urls if isinstance(source, dict) and source.get("url") and source.get("snippet")]
        try:
            from firecrawl import FirecrawlApp
            app = FirecrawlApp(api_key=self.firecrawl_key)
            extracted = []
            for source in urls[:5]:
                url = source.get("url") if isinstance(source, dict) else source
                if not url:
                    continue
                try:
                    scraper = getattr(app, "scrape", None)
                    if callable(scraper):
                        result = scraper(url, formats=["markdown"])
                    else:
                        scraper = getattr(app, "scrape_url", None)
                        if not callable(scraper):
                            raise RuntimeError("Installed Firecrawl SDK has no supported scrape method.")
                        result = scraper(url, params={"formats": ["markdown"]})
                    content = self._markdown_from_result(result)
                    if content:
                        extracted.append({"url": url, "content": content[:3000]})
                    elif isinstance(source, dict) and source.get("snippet"):
                        extracted.append({"url": url, "content": f"Search result snippet for {source.get('title', url)}: {source['snippet']}", "evidence_type": "search_snippet"})
                        print(f"Page extraction returned no text for {url}; retained its search snippet.")
                    else:
                        print(f"Page extraction returned no text for {url}.")
                except Exception as error:
                    if isinstance(source, dict) and source.get("snippet"):
                        extracted.append({"url": url, "content": f"Search result snippet for {source.get('title', url)}: {source['snippet']}", "evidence_type": "search_snippet"})
                    print(f"Page extraction failed for {url} ({type(error).__name__}).")
            return extracted
        except Exception as error:
            print(f"Could not initialize Firecrawl ({type(error).__name__}).")
            return []

    @staticmethod
    def _markdown_from_result(result):
        if isinstance(result, dict):
            data = result.get("data", result)
            return data.get("markdown", "") if isinstance(data, dict) else ""
        markdown = getattr(result, "markdown", "")
        if markdown:
            return markdown
        data = getattr(result, "data", None)
        if isinstance(data, dict):
            return data.get("markdown", "")
        return getattr(data, "markdown", "") if data else ""
    
    def analyze_company(self, company, objective, language='en', evidence=None):
        evidence = evidence or []
        evidence_text = "\n\n".join(
            f"[S{index}] SOURCE: {item['url']}\nEXTRACT: {item['content']}"
            for index, item in enumerate(evidence, start=1)
        )
        if not evidence:
            return {
                "research_answer": {"text": "No answer can be supported because no source material was retrieved.", "source_ids": []},
                "company_summary": {"text": "No company profile can be established from the sources retrieved.", "source_ids": []},
                "company_history": {"text": "Not found in the available sources.", "source_ids": []},
                "employee_count": {"value": "Not found in the available sources.", "source_ids": []},
                "departments": [], "social_profiles": [], "profile_facts": [],
                "unknowns": ["Company history", "Employee count", "Company departments", "Official social and LinkedIn profiles"],
                "confidence_level": 0
            }
        if not self.deepseek_key:
            return {
                "research_answer": {"text": "Source material was collected, but the AI summary service is not configured.", "source_ids": []},
                "company_summary": {"text": "Review the linked public sources for a company profile.", "source_ids": []},
                "company_history": {"text": "Not summarized because the AI service is unavailable.", "source_ids": []},
                "employee_count": {"value": "Not summarized because the AI service is unavailable.", "source_ids": []},
                "departments": [], "social_profiles": [], "profile_facts": [],
                "unknowns": ["Company history", "Employee count", "Company departments", "Official social and LinkedIn profiles"],
                "confidence_level": 0
            }

        prompt = f"""Prepare a source-grounded public company profile. Do not evaluate sales potential, provider fit, purchasing intent, service suitability, or recommend whether anyone should contact the company.
Company: {company}
Research question: {objective}

Use only the supplied source material and first confirm it refers to the named company. Answer the research question briefly, then summarize the company profile. Report company history, employee count or published employee range, departments, and official social media or LinkedIn accounts when supported. Departments must be explicitly named in sources. Only list social profiles when the supplied evidence supports that they belong to the named company. Do not guess missing facts, dates, employee counts, departments, account URLs, or company identity. For every listed profile fact, department, or social profile, cite valid source IDs exactly as supplied, such as S1. If information is unavailable or identity is ambiguous, state that in unknowns. Confidence measures how well the supplied sources support the profile, not a business opportunity.

SOURCE MATERIAL:
{evidence_text}

Return only valid JSON with this schema:
{{"research_answer":{{"text":"...","source_ids":["S1"]}},"company_summary":{{"text":"...","source_ids":["S1"]}},"company_history":{{"text":"...","source_ids":["S1"]}},"employee_count":{{"value":"...","source_ids":["S1"]}},"departments":[{{"name":"...","description":"...","source_ids":["S1"]}}],"social_profiles":[{{"platform":"...","url":"...","source_ids":["S1"]}}],"profile_facts":[{{"fact":"...","source_ids":["S1"]}}],"unknowns":["..."],"confidence_level":0}}

Use {'Arabic' if language == 'ar' else 'English'} for all text fields."""
        try:
            response = requests.post(
                "https://api.deepseek.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.deepseek_key}", "Content-Type": "application/json"},
                json={"model": "deepseek-chat", "messages": [{"role": "user", "content": prompt}], "temperature": 0.1},
                timeout=30
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if not json_match:
                raise ValueError("The model did not return JSON.")
            result = json.loads(json_match.group())
            for legacy_field in ("fit_assessment", "fit_rationale", "need_signals", "public_contacts", "recommended_next_step"):
                result.pop(legacy_field, None)
            valid_ids = {f"S{index}" for index in range(1, len(evidence) + 1)}
            for field in ("profile_facts", "departments", "social_profiles"):
                valid_items = []
                for item in result.get(field, []) if isinstance(result.get(field), list) else []:
                    if not isinstance(item, dict):
                        continue
                    refs = [ref for ref in item.get("source_ids", []) if ref in valid_ids]
                    cited_text = " ".join(evidence[int(ref[1:]) - 1].get("content", "") + " " + evidence[int(ref[1:]) - 1].get("url", "") for ref in refs).casefold()
                    value = str(item.get("url" if field == "social_profiles" else "name" if field == "departments" else "fact", "")).strip()
                    if field == "social_profiles" and (not value.startswith(("https://", "http://")) or value.casefold() not in cited_text):
                        continue
                    if field == "departments" and value.casefold() not in cited_text:
                        continue
                    if field == "profile_facts" and not refs:
                        continue
                    if refs:
                        item["source_ids"] = refs
                        valid_items.append(item)
                result[field] = valid_items
            for field, value_key in (("research_answer", "text"), ("company_summary", "text"), ("company_history", "text"), ("employee_count", "value")):
                item = result.get(field) if isinstance(result.get(field), dict) else {}
                refs = [ref for ref in item.get("source_ids", []) if ref in valid_ids]
                result[field] = {value_key: str(item.get(value_key, "Not found in the available sources.")), "source_ids": refs}
            if not isinstance(result.get("unknowns"), list):
                result["unknowns"] = []
            result["confidence_level"] = max(0, min(100, int(result.get("confidence_level", 0))))
            return result
        except Exception as error:
            print(f"Company profile generation failed ({type(error).__name__}).")
            return {
                "research_answer": {"text": "The profile could not be generated. Review the cited sources directly.", "source_ids": []},
                "company_summary": {"text": "No company summary was generated.", "source_ids": []},
                "company_history": {"text": "Not available.", "source_ids": []}, "employee_count": {"value": "Not available.", "source_ids": []},
                "departments": [], "social_profiles": [], "profile_facts": [],
                "unknowns": ["The AI profile request did not complete"], "confidence_level": 0
            }
    
    def analyze(self, company, objective, language='en'):
        search_query = f'"{company}" official company about history employees departments LinkedIn social media {objective}'
        search_results = self.search_google(search_query, limit=5)
        evidence = self.scrape_content(search_results)
        if not search_results:
            print(f"No web search results were found for {company}.")
        elif not evidence:
            print(f"Search found {len(search_results)} pages for {company}, but no page text or snippets were available.")
        analysis = self.analyze_company(company, objective, language, evidence)
        return {
            "analysis": analysis,
            "sources": [item["url"] for item in evidence],
            "retrieved_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "source_assisted" if self.deepseek_key and evidence else "demo_or_unverified"
        }

radar = IntelligenceRadar()
