from __future__ import annotations

import random
import re
import time
import traceback
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional

from selenium import webdriver
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver import ChromeOptions
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .models import FlightRecord, SearchPair, SearchRequest

CTRIP_URL = "https://flights.ctrip.com/online/channel"


@dataclass
class CtripSelectors:
    origin_input: tuple[str, ...] = (
        "input[name='owDCity']",
        ".form-item-v3.flt-depart input.form-input-v3",
        "input[placeholder*='出发']",
        "input[placeholder*='出发地']",
        "input[aria-label*='出发']",
        "input[aria-label='可输入城市或机场']",
    )
    destination_input: tuple[str, ...] = (
        "input[name='owACity']",
        ".form-item-v3.flt-arrival input.form-input-v3",
        "input[placeholder*='到达']",
        "input[placeholder*='目的地']",
        "input[aria-label*='到达']",
        "input[placeholder*='抵达']",
        "input[aria-label='可输入城市或机场']",
    )
    date_input: tuple[str, ...] = (
        ".flt-date-depart input[aria-label='请选择日期']",
        ".modifyDate.depart-date input",
        "input[placeholder*='日期']",
        "input[aria-label*='日期']",
        "input[data-testid*='date']",
    )
    one_way_buttons: tuple[str, ...] = (
        "li.trip-type-item",
        ".trip-type li",
        "li",
    )
    return_date_wrap: tuple[str, ...] = (
        "#owADatewrap",
        ".flt-date-arrival",
    )
    search_button: tuple[str, ...] = (
        "button.search-btn[type='submit']",
        "button[type='button']",
        "button[type='submit']",
        "button",
        "[data-testid*='search']",
    )
    suggestion_items: tuple[str, ...] = (
        "li[data-u_key='poi_select_city']",
        "ul.cities li[title]",
        ".suggest-item",
        ".poi-item",
        ".city-item",
        "li[role='option']",
        "[class*='suggest'] li",
        "[class*='city'] li",
    )
    popup_close_buttons: tuple[str, ...] = (
        ".close",
        ".btn-close",
        "[class*='close']",
        "[aria-label='关闭']",
    )
    flight_card: tuple[str, ...] = (
        "div.flight-item.domestic",
        "div.flight-item",
        ".flight-item",
        ".list-item",
        ".flight-list-item",
        "[class*='flight'] [class*='item']",
    )
    departure_time: tuple[str, ...] = (
        ".flight-detail .depart-box .time",
        ".depart-box .time",
        ".departure .time",
        "[class*='depart'] [class*='time']",
    )
    arrival_time: tuple[str, ...] = (
        ".flight-detail .arrive-box .time",
        ".arrive-box .time",
        ".arrival .time",
        "[class*='arriv'] [class*='time']",
    )
    departure_airport: tuple[str, ...] = (
        ".depart-box .airport .name",
        ".depart-box .airport",
        ".departure .airport",
        "[class*='depart'] [class*='airport']",
    )
    arrival_airport: tuple[str, ...] = (
        ".arrive-box .airport .name",
        ".arrive-box .airport",
        ".arrival .airport",
        "[class*='arriv'] [class*='airport']",
    )
    price: tuple[str, ...] = (
        ".flight-operate .flight-price .price.over-size.low-price span.price",
        ".flight-operate .flight-price span.price",
        ".price",
        ".base-price",
        ".price-text",
        "[class*='price']",
    )
    airline: tuple[str, ...] = (
        ".flight-airline .airline-name span[id^='airlineName']",
        ".flight-airline .airline-name span",
        ".flight-airline div.airline-name span",
        ".flight-row .flight-airline .airline-name span",
        ".flight-airline .airline-name",
        ".airline-name span",
        ".airline-name",
        ".company-name",
        "[class*='airline']",
    )
    plane_number_block: tuple[str, ...] = (
        ".flight-airline span.plane-No",
        ".flight-row span.plane-No",
        ".flight-airline .plane span.plane-No",
        ".flight-airline .plane .plane-No",
        "span.plane-No",
    )


class CtripFlightScraper:
    def __init__(self, headless: bool = False, timeout_seconds: int = 20) -> None:
        self.timeout_seconds = timeout_seconds
        self.selectors = CtripSelectors()
        self.log_path = Path.cwd() / f"ctrip_scraper_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        self._log_file = self.log_path.open("a", encoding="utf-8")
        options = ChromeOptions()
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1600,1000")
        if headless:
            options.add_argument("--headless=new")
        service = ChromeService(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)
        self.wait = WebDriverWait(self.driver, timeout_seconds)
        self._log(f"Log file: {self.log_path}")

    def close(self) -> None:
        try:
            self.driver.quit()
        finally:
            try:
                self._log_file.flush()
                self._log_file.close()
            except Exception:
                pass

    def _log(self, message: str) -> None:
        now = time.strftime("%H:%M:%S")
        line = f"[ctrip_scraper {now}] {message}"
        print(line)
        try:
            self._log_file.write(line + "\n")
            self._log_file.flush()
        except Exception:
            pass

    def log_exception(self) -> None:
        tb = traceback.format_exc().strip()
        if not tb:
            return
        self._log("--- Exception traceback ---")
        for line in tb.splitlines():
            self._log(line)

    def _safe_text(self, root, selectors: Iterable[str], default: str = "") -> str:
        for selector in selectors:
            try:
                value = root.find_element(By.CSS_SELECTOR, selector).text.strip()
                if value:
                    return value
            except NoSuchElementException:
                continue
        return default

    def _first_visible(self, selectors: Iterable[str], step_name: str = "unknown"):
        per_selector_timeout = min(3, self.timeout_seconds)
        for selector in selectors:
            try:
                short_wait = WebDriverWait(self.driver, per_selector_timeout)
                element = short_wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, selector)))
                self._log(f"{step_name}: matched selector `{selector}`")
                return element
            except TimeoutException:
                total_count = len(self.driver.find_elements(By.CSS_SELECTOR, selector))
                self._log(f"{step_name}: selector `{selector}` not visible (found={total_count})")
                continue
        raise TimeoutException(f"{step_name}: no visible element found by selectors: {selectors}")

    def _fill_city(self, selectors: Iterable[str], city: str) -> None:
        self._log(f"Fill city start: {city}")
        node = self._first_visible(selectors, step_name=f"city_input:{city}")
        node.click()
        node.send_keys(Keys.CONTROL, "a")
        node.send_keys(Keys.BACKSPACE)
        node.send_keys(city)
        if self._select_suggestion(city):
            self._log(f"City suggestion clicked: {city}")
        else:
            self._log(f"City suggestion not found, fallback ENTER: {city}")
            time.sleep(0.25)
            node.send_keys(Keys.ENTER)
        time.sleep(0.2)

    def _select_suggestion(self, city: str) -> bool:
        target = city.strip()
        if not target:
            return False
        end_at = time.time() + 2.5
        while time.time() < end_at:
            for selector in self.selectors.suggestion_items:
                options = self.driver.find_elements(By.CSS_SELECTOR, selector)
                for option in options:
                    text = option.text.strip()
                    if not text:
                        continue
                    if target in text or text in target:
                        try:
                            option.click()
                            return True
                        except Exception:
                            continue
            time.sleep(0.15)
        return False

    def _dismiss_possible_popups(self) -> None:
        for selector in self.selectors.popup_close_buttons:
            for button in self.driver.find_elements(By.CSS_SELECTOR, selector):
                try:
                    if button.is_displayed():
                        button.click()
                        time.sleep(0.1)
                except Exception:
                    continue

    @staticmethod
    def _last_day_of_month(year: int, month: int) -> date:
        if month == 12:
            return date(year, 12, 31)
        return date(year, month + 1, 1) - timedelta(days=1)

    def _parse_calendar_block_month(self, block) -> tuple[int, int]:
        year_el = block.find_element(By.CSS_SELECTOR, ".date-m .year")
        month_el = block.find_element(By.CSS_SELECTOR, ".date-m .month")
        ym = re.search(r"(\d{4})", year_el.text)
        mm = re.search(r"(\d{1,2})", month_el.text)
        if not ym or not mm:
            raise ValueError(f"Bad month header: {year_el.text!r} {month_el.text!r}")
        return int(ym.group(1)), int(mm.group(1))

    def _fill_date(self, date_value: str) -> None:
        self._log(f"Fill date via calendar UI: {date_value}")
        try:
            target = datetime.strptime(date_value, "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValueError(f"Invalid date: {date_value}") from exc

        try:
            node = self._first_visible(self.selectors.date_input, step_name="date_input")
        except TimeoutException:
            self._log("Date input not found; skip date selection")
            return

        node.click()
        time.sleep(0.45)
        try:
            self.wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, ".date-multi")))
        except TimeoutException:
            self._log("Calendar panel .date-multi did not open; abort date selection")
            return

        testid = f"date-day-{date_value}"
        max_rounds = 40

        for round_idx in range(max_rounds):
            cells = self.driver.find_elements(By.CSS_SELECTOR, f".date-multi div.date-day[data-testid='{testid}']")
            for cell in cells:
                if not cell.is_displayed():
                    continue
                cls = cell.get_attribute("class") or ""
                if "date-disabled" not in cls:
                    try:
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", cell)
                        time.sleep(0.15)
                        cell.click()
                        self._log(f"Calendar day clicked: {date_value} (round {round_idx + 1})")
                        time.sleep(0.35)
                        self._dismiss_date_picker_overlay()
                        return
                    except Exception as exc:
                        self._log(f"Day click failed, try JS: {exc}")
                        try:
                            self.driver.execute_script("arguments[0].click();", cell)
                            self._log(f"Calendar day JS-clicked: {date_value}")
                            time.sleep(0.35)
                            self._dismiss_date_picker_overlay()
                            return
                        except Exception as exc2:
                            self._log(f"JS day click failed: {exc2}")

            blocks = self.driver.find_elements(By.CSS_SELECTOR, ".date-multi .date-picker-block")
            if not blocks:
                self._log("No .date-picker-block in calendar; retry")
                time.sleep(0.4)
                continue

            try:
                y_left, m_left = self._parse_calendar_block_month(blocks[0])
            except Exception as exc:
                self._log(f"Parse left month failed: {exc}")
                time.sleep(0.4)
                continue

            first_visible = date(y_left, m_left, 1)
            if len(blocks) >= 2:
                y_right, m_right = self._parse_calendar_block_month(blocks[1])
                last_visible = self._last_day_of_month(y_right, m_right)
            else:
                last_visible = self._last_day_of_month(y_left, m_left)

            self._log(
                f"Calendar range round {round_idx + 1}: {first_visible} .. {last_visible}, target={target}"
            )

            if target < first_visible:
                prev_nodes = blocks[0].find_elements(By.CSS_SELECTOR, ".date-title .prev-ico")
                if not prev_nodes:
                    raise TimeoutException("Prev month control not found on left calendar")
                prev_el = prev_nodes[0]
                pcls = prev_el.get_attribute("class") or ""
                if "disable" in pcls:
                    raise TimeoutException(f"Prev month disabled; cannot reach {target} from {first_visible}")
                prev_el.click()
                self._log("Clicked prev month (left panel)")
            elif target > last_visible:
                block_for_next = blocks[-1]
                next_nodes = block_for_next.find_elements(By.CSS_SELECTOR, ".date-title .next-ico")
                if not next_nodes:
                    raise TimeoutException("Next month control not found on calendar")
                next_nodes[0].click()
                self._log("Clicked next month (right panel)")
            else:
                for cell in cells:
                    cls = cell.get_attribute("class") or ""
                    if "date-disabled" in cls:
                        self._log("Target day is disabled in calendar (may be unavailable)")
                        break
                else:
                    self._log("Target in visible month range but day cell not found; retry")
            time.sleep(0.45)

        raise TimeoutException(f"Could not select depart date {date_value} in calendar after {max_rounds} steps")

    def _ensure_one_way(self) -> None:
        self._log("Ensure one-way mode start")
        clicked = False
        for selector in self.selectors.one_way_buttons:
            nodes = self.driver.find_elements(By.CSS_SELECTOR, selector)
            for node in nodes:
                text = node.text.strip().replace(" ", "")
                if "单程" not in text:
                    continue
                try:
                    node.click()
                    clicked = True
                    self._log(f"One-way option clicked by selector `{selector}`")
                    time.sleep(0.4)
                    break
                except Exception:
                    continue
            if clicked:
                break
        if not clicked:
            self._log("One-way option not found; continue with current mode")
        # Re-check if return date is still visible, if so attempt extra clicks.
        for selector in self.selectors.return_date_wrap:
            wraps = self.driver.find_elements(By.CSS_SELECTOR, selector)
            for wrap in wraps:
                try:
                    cls = wrap.get_attribute("class") or ""
                    displayed = wrap.is_displayed()
                    if displayed and "hide" not in cls:
                        self._log(f"Return date still visible with selector `{selector}`, retry one-way click")
                        for _ in range(2):
                            for item in self.driver.find_elements(By.CSS_SELECTOR, "li"):
                                if "单程" in (item.text or ""):
                                    try:
                                        item.click()
                                        time.sleep(0.3)
                                    except Exception:
                                        continue
                except Exception:
                    continue

    def _dismiss_date_picker_overlay(self) -> None:
        self._log("Dismiss date picker overlay (ESC)")
        try:
            body = self.driver.find_element(By.TAG_NAME, "body")
            for _ in range(4):
                body.send_keys(Keys.ESCAPE)
                time.sleep(0.12)
        except Exception:
            pass

    def _click_search_button(self, button, selector: str, label: str) -> None:
        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", button)
        time.sleep(0.2)
        try:
            button.click()
            self._log(f"Search button clicked by selector `{selector}` with text `{label}`")
        except ElementClickInterceptedException as exc:
            self._log(f"Search click intercepted ({exc}); retry with JS click")
            try:
                self.driver.execute_script("arguments[0].click();", button)
                self._log(f"Search button JS-clicked by selector `{selector}` with text `{label}`")
            except Exception as js_exc:
                self._log(f"JS click also failed: {js_exc}")
                raise

    def _trigger_search(self) -> None:
        self._log("Trigger search start")
        self._dismiss_date_picker_overlay()
        for selector in self.selectors.search_button:
            buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
            for button in buttons:
                txt = button.text.strip()
                if "搜索" in txt or "查询" in txt:
                    self._click_search_button(button, selector, txt)
                    return
        self._log("Search button not found by known selectors")

    @staticmethod
    def _extract_time_from_text(text: str) -> str:
        matched = re.search(r"\b([01]\d|2[0-3]):[0-5]\d\b", text)
        return matched.group(0) if matched else ""

    @staticmethod
    def _extract_price_from_text(text: str) -> str:
        matched = re.search(r"(¥|￥)\s*\d+", text)
        return matched.group(0) if matched else ""

    def _airline_from_card(self, card) -> str:
        name = self._safe_text(card, self.selectors.airline)
        if name:
            return name
        try:
            img = card.find_element(By.CSS_SELECTOR, ".flight-airline img.airline-logo")
            alt = (img.get_attribute("alt") or "").strip()
            if alt:
                return alt
        except NoSuchElementException:
            pass
        return ""

    def _flight_number_from_comfort_id(self, card) -> str:
        try:
            for sel in (".flight-airline .plane[id^='comfort-']", ".plane[id^='comfort-']"):
                try:
                    el = card.find_element(By.CSS_SELECTOR, sel)
                except NoSuchElementException:
                    continue
                pid = el.get_attribute("id") or ""
                m = re.search(r"comfort-([A-Za-z]{1,3}\d{2,4})(?:_|$)", pid)
                if m:
                    return m.group(1).upper()
        except Exception:
            pass
        return ""

    @staticmethod
    def _normalize_flight_no_token(text: str) -> str:
        compact = re.sub(r"\s+", "", (text or "").replace("\u00a0", ""))
        m = re.search(r"([A-Za-z]{1,3}\d{2,4})", compact)
        return m.group(1).upper() if m else ""

    def _first_text_node_before_child_spans(self, el) -> str:
        try:
            head = self.driver.execute_script(
                """
                var el = arguments[0];
                var out = '';
                for (var i = 0; i < el.childNodes.length; i++) {
                  var n = el.childNodes[i];
                  if (n.nodeType === 3) { out += n.textContent; }
                }
                return out;
                """,
                el,
            )
            return (head or "").replace("\u00a0", " ").strip()
        except Exception:
            return ""

    def _inner_aircraft_span_text(self, plane_no_el) -> str:
        try:
            inner = plane_no_el.find_element(By.XPATH, "./span")
            return (inner.text or "").strip()
        except NoSuchElementException:
            return ""

    def _parse_plane_no_element(self, el) -> tuple[str, str]:
        """
        结构: <span class="plane-No">{航班号}&nbsp;<span class="">{执飞机型}</span></span>
        """
        html = el.get_attribute("outerHTML") or ""
        m = re.search(
            r'class=["\']plane-No["\'][^>]*>\s*([^<&]+?)\s*(?:&nbsp;|&#160;|\u00a0)\s*<span[^>]*>([^<]*)</span>',
            html,
            re.IGNORECASE | re.DOTALL,
        )
        if not m:
            m = re.search(
                r"plane-No[^>]*>\s*([^<&]+?)\s*(?:&nbsp;|&#160;|\u00a0)\s*<span[^>]*>([^<]*)</span>",
                html,
                re.IGNORECASE | re.DOTALL,
            )
        flight_number = ""
        aircraft = ""
        if m:
            flight_number = self._normalize_flight_no_token(m.group(1))
            aircraft = (m.group(2) or "").strip()
        if not flight_number:
            flight_number = self._normalize_flight_no_token(self._first_text_node_before_child_spans(el))
        if not aircraft:
            aircraft = self._inner_aircraft_span_text(el)
        if not flight_number:
            raw = (el.text or "").replace("\u00a0", " ").strip()
            if aircraft:
                raw = raw.replace(aircraft, "", 1).strip()
            flight_number = self._normalize_flight_no_token(raw)
        return flight_number, aircraft

    def _parse_plane_no_from_card(self, card) -> tuple[str, str]:
        plane_el = None
        for selector in self.selectors.plane_number_block:
            try:
                plane_el = card.find_element(By.CSS_SELECTOR, selector)
                break
            except NoSuchElementException:
                continue
        if plane_el is None:
            return self._flight_number_from_comfort_id(card), ""
        fn, ac = self._parse_plane_no_element(plane_el)
        if not fn:
            fn = self._flight_number_from_comfort_id(card)
        return fn, ac

    def _is_codeshare_card(self, card) -> bool:
        return bool(card.find_elements(By.CSS_SELECTOR, "span.plane-share[data-tip='true']"))

    @staticmethod
    def _normalize_price_text(price_text: str) -> str:
        if not price_text:
            return ""
        compact = re.sub(r"\s+", "", price_text)
        matched = re.search(r"(¥|￥)\d+", compact)
        if matched:
            return matched.group(0)
        digits = re.search(r"\d+", compact)
        if digits:
            return f"¥{digits.group(0)}"
        return compact

    @staticmethod
    def _pick_cards(driver, selectors: Iterable[str]):
        all_cards = []
        for selector in selectors:
            cards = driver.find_elements(By.CSS_SELECTOR, selector)
            if cards:
                all_cards.extend(cards)
        return all_cards

    def _load_all_cards_by_scroll(self, max_scrolls: int = 35, stable_rounds: int = 4):
        previous_count = -1
        unchanged_rounds = 0
        best_cards = []
        for idx in range(max_scrolls):
            cards = self._pick_cards(self.driver, self.selectors.flight_card)
            count = len(cards)
            if count > len(best_cards):
                best_cards = cards
            self._log(f"Scroll load round={idx + 1}, cards={count}")
            if count == previous_count:
                unchanged_rounds += 1
            else:
                unchanged_rounds = 0
            if unchanged_rounds >= stable_rounds:
                self._log("No new cards detected after scrolling; stop scrolling")
                break
            previous_count = count
            self.driver.execute_script("window.scrollBy(0, Math.floor(window.innerHeight * 0.85));")
            wait_seconds = random.randint(1, 5)
            self._log(f"Random wait after scroll: {wait_seconds}s")
            time.sleep(wait_seconds)
        return best_cards

    @staticmethod
    def _in_time_range(departure_time: str, start_time: Optional[str], end_time: Optional[str]) -> bool:
        if not departure_time or ":" not in departure_time:
            return True
        if not start_time and not end_time:
            return True
        dep = departure_time.strip()
        if start_time and dep < start_time:
            return False
        if end_time and dep > end_time:
            return False
        return True

    def scrape_one_pair(self, request: SearchRequest, pair: SearchPair, max_retries: int = 2) -> List[FlightRecord]:
        last_error: Exception | None = None
        for retry_idx in range(max_retries + 1):
            try:
                self._log(f"Scrape pair start: {pair.origin} -> {pair.destination}, attempt={retry_idx + 1}")
                return self._scrape_one_pair_impl(request, pair)
            except TimeoutException as exc:
                last_error = exc
                self._log(f"Attempt failed with TimeoutException: {exc}")
                self.log_exception()
                self.driver.refresh()
                time.sleep(1)
        if last_error:
            raise last_error
        return []

    def _scrape_one_pair_impl(self, request: SearchRequest, pair: SearchPair) -> List[FlightRecord]:
        self._log("Open ctrip page")
        self.driver.get(CTRIP_URL)
        self._dismiss_possible_popups()
        self._ensure_one_way()
        self._log("Fill origin")
        self._fill_city(self.selectors.origin_input, pair.origin)
        self._log("Fill destination")
        self._fill_city(self.selectors.destination_input, pair.destination)
        self._fill_date(request.date)
        try:
            date_node = self._first_visible(self.selectors.date_input, step_name="date_input_verify")
            self._log(f"Date before search verify: {(date_node.get_attribute('value') or '').strip()}")
        except TimeoutException:
            self._log("Date verify skipped: date input not visible")
        self._trigger_search()
        self._log("Wait 10s after search for first results to load")
        time.sleep(10)

        self._log("Wait for flight cards")
        self.wait.until(lambda _d: len(self._pick_cards(self.driver, self.selectors.flight_card)) > 0)
        cards = self._load_all_cards_by_scroll()
        self._log(f"Flight cards loaded: {len(cards)}")
        records: List[FlightRecord] = []
        seen_keys: set[tuple[str, str, str, str, str, str]] = set()
        card_index = 0
        for card in cards:
            self._log(f"Parsing card: {card_index} / {len(cards)}")
            card_index += 1
            departure_time = self._safe_text(card, self.selectors.departure_time)
            raw_text = card.text.strip()
            if not departure_time:
                departure_time = self._extract_time_from_text(raw_text)
            if not self._in_time_range(departure_time, request.start_time, request.end_time):
                continue
            arrival_time = self._safe_text(card, self.selectors.arrival_time)
            price_text = self._normalize_price_text(self._safe_text(card, self.selectors.price))
            if not price_text:
                price_text = self._normalize_price_text(self._extract_price_from_text(raw_text))
            airline_name = self._airline_from_card(card)
            flight_number, aircraft_model = self._parse_plane_no_from_card(card)
            is_codeshare = self._is_codeshare_card(card)
            record_key = (
                flight_number,
                departure_time,
                arrival_time,
                self._safe_text(card, self.selectors.departure_airport),
                self._safe_text(card, self.selectors.arrival_airport),
                airline_name,
            )
            if record_key in seen_keys:
                continue
            seen_keys.add(record_key)
            records.append(
                FlightRecord(
                    origin_city=pair.origin,
                    destination_city=pair.destination,
                    flight_date=request.date,
                    departure_time=departure_time,
                    arrival_time=arrival_time,
                    departure_airport=record_key[3],
                    arrival_airport=record_key[4],
                    min_price=price_text,
                    airline=airline_name,
                    flight_number=flight_number,
                    aircraft_model=aircraft_model,
                    is_codeshare=is_codeshare,
                )
            )
        self._log(f"Parsed records count: {len(records)}")
        return records
