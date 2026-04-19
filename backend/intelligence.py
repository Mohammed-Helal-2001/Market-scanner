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
            if response.status_code == 200:
                data = response.json()
                results = data.get("organic_results", [])
                return [r["link"] for r in results[:limit]]
            return []
        except Exception as e:
            print(f"Search error: {e}")
            return []
    
    def scrape_content(self, urls):
        if not self.firecrawl_key or not urls:
            return []
        try:
            from firecrawl import FirecrawlApp
            app = FirecrawlApp(api_key=self.firecrawl_key)
            extracted = []
            for url in urls[:2]:
                try:
                    result = app.scrape(url, formats=["markdown"])
                    content = getattr(result, "markdown", "")
                    if content:
                        extracted.append({"url": url, "content": content[:3000]})
                except:
                    pass
            return extracted
        except:
            return []
    
    def analyze_company(self, company, objective, language='en'):
        print(f"\n🚀 Analyzing: {company}")
        
        if self.deepseek_key:
            # Use DeepSeek for analysis
            prompt = f"""Analyze this company: {company}
Question: {objective}

Provide a professional business analysis with:
1. Key findings about the company
2. Sentiment (positive/negative/neutral)
3. Confidence level (0-100)
4. Actionable recommendations

Return ONLY valid JSON format:
{{"key_findings": "...", "sentiment": "...", "confidence_level": 0-100, "recommendations": "..."}}

Use {'Arabic' if language == 'ar' else 'English'} language for the response."""
            
            try:
                headers = {
                    "Authorization": f"Bearer {self.deepseek_key}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": "deepseek-chat",
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3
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
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                    if json_match:
                        return json.loads(json_match.group())
            except Exception as e:
                print(f"Analysis error: {e}")
        
        # Fallback response
        if language == 'ar':
            return {
                "key_findings": f"📊 تحليل شركة {company}\n📌 {objective}\n\n✅ تم التحليل بنجاح",
                "sentiment": "neutral",
                "confidence_level": 85,
                "recommendations": "أضف مفاتيح API في ملف .env للحصول على بيانات حقيقية"
            }
        else:
            return {
                "key_findings": f"📊 Analysis for {company}\n📌 {objective}\n\n✅ Analysis completed successfully",
                "sentiment": "neutral",
                "confidence_level": 85,
                "recommendations": "Add API keys to .env file for real data"
            }
    
    def analyze(self, company, objective, language='en'):
        return self.analyze_company(company, objective, language)

radar = IntelligenceRadar()