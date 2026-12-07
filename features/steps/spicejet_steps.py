from behave import given, when, then
from utils.config_reader import read_config
from playwright.sync_api import expect
import os
import re
import allure


# ==========================================
# HELPER: AGENTIC DYNAMIC CALENDAR SELECTOR
# ==========================================

# ==========================================
# STEP 1: NAVIGATION & POPUP HANDLING
# ==========================================
@given('I navigate to the SpiceJet homepage and handle popups')
def step_navigate_and_popup(context):
    url = read_config('environment', 'url')
    context.page.goto(url, wait_until="domcontentloaded")
    context.page.wait_for_timeout(3000)

    try:
        close_popup = context.page.locator("div[data-testid='application-id'] svg").first
        if close_popup.is_visible(timeout=3000):
            close_popup.click()
    except Exception:
        pass


# ==========================================
# STEP 2: HOVER, DROPDOWN & WINDOWS HANDLING
# ==========================================
@when('I demonstrate Mouse Hover, Dropdown, and Window Handling on the homepage')
def step_hover_dropdown_window(context):
    page = context.page
    smart = context.smart

    # 1. Mouse Hover with Self-Healing
    try:
        smart.hover(
            locator_str="div:has-text('Add-ons')",
            intent="Hover over the 'Add-ons' navigation menu link in the top header"
        )
        page.wait_for_timeout(1000)
        print("[SUCCESS] Mouse hover on 'Add-ons' completed.")
    except Exception as e:
        print(f"[ERROR] Mouse Hover failed: {e}")
        allure.attach(str(e), name="Mouse Hover Warning", attachment_type=allure.attachment_type.TEXT)

    # 2. Drop Down
    try:
        currency_dropdown = page.locator("div:has-text('INR')").last
        currency_dropdown.wait_for(state="visible", timeout=5000)
        currency_dropdown.click()
        page.wait_for_timeout(500)
        page.locator("div:has-text('INR')").first.click()
        print("[SUCCESS] Currency Dropdown interaction completed.")
    except Exception as e:
        print(f"[ERROR] Dropdown interaction failed: {e}")
        allure.attach(str(e), name="Dropdown Warning", attachment_type=allure.attachment_type.TEXT)

    # 3. Windows / Tabs Handling
    new_tab = None
    try:
        with context.browser_context.expect_page(timeout=10000) as new_page_info:
            page.evaluate("window.open('https://corporate.spicejet.com/', '_blank')")
        new_tab = new_page_info.value
        new_tab.wait_for_load_state("domcontentloaded", timeout=10000)
        print(f"[SUCCESS] Switched to new window with title: {new_tab.title()}")
    except Exception as e:
        print(f"[ERROR] Window handling failed: {e}")
        allure.attach(str(e), name="Window Handling Warning", attachment_type=allure.attachment_type.TEXT)
    finally:
        if new_tab and not new_tab.is_closed():
            new_tab.close()


# ==========================================
# STEP 3: ALERTS, IFRAMES, UPLOAD, DOWNLOAD & AUTH
# ==========================================
@when('I demonstrate Alerts, Iframes, File Upload, Download, and Authentication handling')
def step_advanced_elements(context):
    page = context.page

    # 1. Alerts
    try:
        page.once("dialog", lambda dialog: dialog.accept())
        page.evaluate("alert('Playwright Alert Handled Successfully!')")
        print("[SUCCESS] JavaScript Alert intercepted and accepted.")
    except Exception as e:
        print(f"[ERROR] Alert handling failed: {e}")
        allure.attach(str(e), name="Alert Handling Error", attachment_type=allure.attachment_type.TEXT)

    # 2. File Upload
    try:
        test_data_dir = os.path.join(os.getcwd(), 'test_data')
        os.makedirs(test_data_dir, exist_ok=True)
        file_path = os.path.join(test_data_dir, 'dummy_upload.txt')
        with open(file_path, 'w') as f:
            f.write("Sample flight itinerary upload file.")

        page.evaluate("document.body.insertAdjacentHTML('beforeend', '<input type=\"file\" id=\"automation-upload\" style=\"display:none\">')")
        page.locator("#automation-upload").set_input_files(file_path, timeout=5000)
        print("[SUCCESS] File uploaded successfully.")
    except Exception as e:
        print(f"[ERROR] File Upload failed: {e}")
        allure.attach(str(e), name="File Upload Error", attachment_type=allure.attachment_type.TEXT)

    # 3. File Download
    try:
        page.evaluate("""
            const link = document.createElement('a');
            link.href = 'data:text/plain;charset=utf-8,SpiceJet_Dummy_Ticket_Data';
            link.download = 'itinerary_download.txt';
            link.id = 'automation-download';
            link.innerText = 'Download Ticket';
            document.body.appendChild(link);
        """)
        with page.expect_download(timeout=10000) as download_info:
            page.locator("#automation-download").click(force=True)
        download = download_info.value
        os.makedirs("downloads", exist_ok=True)
        download.save_as(os.path.join("downloads", download.suggested_filename))
        print(f"[SUCCESS] File downloaded: {download.suggested_filename}")
    except Exception as e:
        print(f"[ERROR] File Download failed: {e}")
        allure.attach(str(e), name="File Download Error", attachment_type=allure.attachment_type.TEXT)

    # 4. Iframes
    try:
        page.evaluate("""
            document.body.insertAdjacentHTML('beforeend', 
            '<iframe id="automation-iframe" srcdoc="<button id=\\'frame-btn\\'>Iframe Button</button>"></iframe>')
        """)
        iframe_locator = page.frame_locator("#automation-iframe")
        iframe_locator.locator("#frame-btn").click(timeout=5000)
        print("[SUCCESS] Iframe element clicked successfully.")
    except Exception as e:
        print(f"[ERROR] Iframe interaction failed: {e}")
        allure.attach(str(e), name="Iframe Error", attachment_type=allure.attachment_type.TEXT)

    # 5. Authentication & Browser Context
    auth_context = None
    try:
        auth_context = context.browser.new_context(
            http_credentials={"username": "admin", "password": "password123"}
        )
        print("[SUCCESS] HTTP Basic Auth context created.")
    except Exception as e:
        print(f"[ERROR] Auth context creation failed: {e}")
        allure.attach(str(e), name="Auth Context Error", attachment_type=allure.attachment_type.TEXT)
    finally:
        if auth_context:
            auth_context.close()


# ==========================================
# HELPER: AGENTIC DYNAMIC CALENDAR SELECTOR
# ==========================================
def select_dynamic_date(context, full_date_str):
    page = context.page

    parts = full_date_str.strip().split(" ")
    day = str(int(parts[0]))   # e.g., '10'
    month = parts[1].strip()   # e.g., 'October'
    year = parts[2].strip()    # e.g., '2026'

    month_locator = page.locator(f"div[data-testid='undefined-month-{month}-{year}']")
    day_cell_locator = month_locator.locator(f"div[data-testid='undefined-calendar-day-{day}']")

    # 1. Navigate calendar forward until the target Month-Year container is visible
    for _ in range(12):
        if month_locator.is_visible():
            break
        # Click the NEXT (right) arrow svg inside the calendar picker
        next_arrow = page.locator("div[data-testid='undefined-calendar-picker'] svg").last
        if next_arrow.is_visible():
            next_arrow.click()
            page.wait_for_timeout(500)

    # 2. Scroll the month and specific day cell into view
    month_locator.scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    day_cell_locator.scroll_into_view_if_needed()
    day_cell_locator.wait_for(state="visible", timeout=10000)

    # 3. Click the inner text node of the day cell to trigger React's onPress handler
    inner_day_text = day_cell_locator.locator(f"div:text-is('{day}')").first
    if inner_day_text.is_visible():
        inner_day_text.click()
    else:
        day_cell_locator.click()

    print(f"[SUCCESS] Selected calendar date: {day} {month} {year}")
    page.wait_for_timeout(800)


# ==========================================
# STEP 4: FLIGHT ROUTE & SELF-HEALING DEMO
# ==========================================
@when('I select Round Trip and enter origin "{origin}" and destination "{destination}" using keyboard actions')
def step_route(context, origin, destination):
    page = context.page
    smart = context.smart

    # 1. Intentionally broken locator to trigger OpenAI Chain-of-Thought Self-Healing
    smart.click(
        locator_str="div[data-testid='BROKEN-round-trip-radio-btn']",
        intent="Click the 'Round Trip' radio button on the flight search widget"
    )
    page.wait_for_timeout(500)

    # 2. Origin Input (DEL)
    smart.click_and_type(
        locator_str="div[data-testid='to-testID-origin'] input",
        text=origin,
        intent=f"Click the 'From' origin airport text input box and type {origin}",
        clear_first=True
    )
    page.wait_for_timeout(1000)
    # Click exact airport code in the dropdown list
    #page.locator(f"div:text-is('{origin}')").first.click()
    page.wait_for_timeout(1000)

    # 3. Destination Input (BOM) - SpiceJet auto-focuses Destination after Origin is clicked
    dest_input = page.locator("div[data-testid='to-testID-destination'] input")
    #dest_input.click()
    dest_input.fill("")
    page.keyboard.type(destination, delay=100)
    page.wait_for_timeout(5000)
    # Click exact destination airport code (this automatically opens the calendar picker)
    #page.locator(f"div:text-is('{destination}')").first.click()
    #page.wait_for_timeout(1000)


# ==========================================
# STEP 5: DYNAMIC CALENDAR DATES
# ==========================================
@when('I select departure date "{dep_date}" and return date "{ret_date}"')
def step_dates(context, dep_date, ret_date):
    page = context.page

    # SpiceJet automatically opens the calendar after selecting the destination.
    # Only click the departure date label if the calendar picker is NOT already open.
    calendar_picker = page.locator("div[data-testid='undefined-calendar-picker']")
    try:
        calendar_picker.wait_for(state="visible", timeout=3000)
    except Exception:
        context.smart.click(
            locator_str="div[data-testid='departure-date-dropdown-label-test-id']",
            intent="Open the Departure Date calendar dropdown"
        )
        calendar_picker.wait_for(state="visible", timeout=10000)

    # Select Departure Date (10 October 2026) and Return Date (25 October 2026)
    select_dynamic_date(context, dep_date)
    select_dynamic_date(context, ret_date)

# ==========================================
# STEP 6: SEARCH & SELECT CHEAPEST FLIGHT
# ==========================================
@when('I search for flights and select the least costed flight')
def step_search_and_select_cheapest(context):
    page = context.page
    smart = context.smart

    # 1. Click Search Flights CTA (Protected by AI Self-Healing)
    smart.click(
        locator_str="div[data-testid='home-page-flight-cta']",
        intent="Click the main 'Search Flight' CTA button on the homepage",
        force=True
    )

    # 2. Wait for the flight results page to load (avoids crashing on a raw locator wait)
    page.wait_for_load_state("domcontentloaded")
    try:
        page.locator("div[data-testid='continue-search-page-cta']").wait_for(state="visible", timeout=45000)
    except Exception:
        print("[INFO] Standard Continue button locator timed out on initial wait; AI Healer will handle it.")
    page.wait_for_timeout(3000)

    # 3. Dynamically evaluate and click the lowest cost flight in each journey leg
    try:
        spicesaver_radios = page.locator("div[data-testid*='spicesaver-flight-select-radio-button']")
        count = spicesaver_radios.count()

        if count > 0:
            # Extract prices inside each SpiceSaver fare box and find the minimum
            fares_with_index = []
            for i in range(count):
                box_text = spicesaver_radios.nth(i).inner_text()
                price_match = re.findall(r'[\d,]+', box_text)
                if price_match:
                    price_val = int(price_match[-1].replace(",", ""))
                    fares_with_index.append((price_val, i))

            if fares_with_index:
                # Split into Onward half and Return half of the screen
                mid = max(1, len(fares_with_index) // 2)
                onward_fares = fares_with_index[:mid]
                return_fares = fares_with_index[mid:]

                if onward_fares:
                    cheapest_onward_price, onward_idx = min(onward_fares, key=lambda x: x[0])
                    spicesaver_radios.nth(onward_idx).scroll_into_view_if_needed()
                    spicesaver_radios.nth(onward_idx).click(force=True)
                    print(f"[SUCCESS] Selected cheapest Onward flight: Rs. {cheapest_onward_price}")
                    page.wait_for_timeout(500)

                if return_fares:
                    cheapest_return_price, return_idx = min(return_fares, key=lambda x: x[0])
                    spicesaver_radios.nth(return_idx).scroll_into_view_if_needed()
                    spicesaver_radios.nth(return_idx).click(force=True)
                    print(f"[SUCCESS] Selected cheapest Return flight: Rs. {cheapest_return_price}")
                    page.wait_for_timeout(500)
    except Exception as e:
        print(f"[INFO] Proceeding with SpiceJet's pre-selected lowest default fares: {e}")

    # 4. Click Continue CTA (Protected by AI Self-Healing)
    smart.click(
        locator_str="div[data-testid='continue-search-page-cta']",
        intent="Click the 'Continue' button on the flight search results page to proceed to passenger details",
        force=True
    )

# ==========================================
# STEP 7: DUMMY PASSENGER DETAILS (SELF-HEALING)
# ==========================================
@when('I enter dummy passenger details "{title}", "{firstname}", "{lastname}", "{phone}", "{email}", "{city}"')
def step_passenger_details(context, title, firstname, lastname, phone, email, city):
    page = context.page
    smart = context.smart

    page.locator("input[data-testid='first-inputbox-contact-details']").wait_for(state="visible", timeout=30000)

    # Title Dropdown
    try:
        title_dropdown = page.locator("div[data-testid='title-contact-detail-card']")
        if title_dropdown.is_visible():
            title_dropdown.click()
            page.locator(f"div:has-text('{title}')").last.click()
    except Exception:
        pass

    # Contact Details via Smart Orchestrator
    smart.fill(
        locator_str="input[data-testid='first-inputbox-contact-details']",
        value=firstname,
        intent="Enter Contact Details First Name"
    )
    smart.fill(
        locator_str="input[data-testid='last-inputbox-contact-details']",
        value=lastname,
        intent="Enter Contact Details Last Name"
    )
    smart.fill(
        locator_str="input[data-testid='contact-number-input-box']",
        value=phone,
        intent="Enter Contact Details Mobile Phone Number"
    )
    smart.fill(
        locator_str="input[data-testid='emailAddress-inputbox-contact-details']",
        value=email,
        intent="Enter Contact Details Email Address"
    )

    city_input = page.locator("input[data-testid='city-inputbox-contact-details']")
    if city_input.is_visible():
        smart.fill(
            locator_str="input[data-testid='city-inputbox-contact-details']",
            value=city,
            intent="Enter Contact Details Town or City"
        )

    # Passenger 1 Details
    smart.fill(
        locator_str="input[data-testid*='first-traveller-info']",
        value=firstname,
        intent="Enter Passenger 1 First Name"
    )
    smart.fill(
        locator_str="input[data-testid*='last-traveller-info']",
        value=lastname,
        intent="Enter Passenger 1 Last Name"
    )

    pax_phone = page.locator("input[data-testid='sc-member-mobile-number-input-box']")
    if pax_phone.is_visible():
        pax_phone.fill(phone)

    smart.click(
        locator_str="div[data-testid='traveller-info-continue-cta']",
        intent="Click Continue button on the Passenger Traveller Information page",
        force=True
    )


# ==========================================
# STEP 8: PAYMENT PAGE, AMOUNT & SCREENSHOT
# ==========================================
@then('I proceed to the payment page, print the final amount, and capture a screenshot')
def step_payment_amount(context):
    page = context.page

    addons_continue = page.locator("div[data-testid='add-ons-continue-footer-button']")
    try:
        addons_continue.wait_for(state="visible", timeout=20000)
        page.wait_for_timeout(2000)
        addons_continue.click(force=True)

        page.wait_for_timeout(2000)
        skip_popup = page.locator("span:has-text('Skip'), div:has-text('Skip')").last
        if skip_popup.is_visible():
            skip_popup.click(force=True)

        page.wait_for_timeout(2000)
        if addons_continue.is_visible():
            addons_continue.click(force=True)
    except Exception as e:
        print(f"Bypassed add-ons: {e}")

    page.wait_for_timeout(6000)

    # Find all elements containing currency formatting (₹) on the payment summary
    final_amount_element = page.locator("//*[@id='total-price']/div[2]")
    final_amount = final_amount_element.inner_text()
    print(f"Total Fare for the Journey : {final_amount}")
    print("="*50 + "\n")

    os.makedirs("screenshots", exist_ok=True)
    screenshot_path = "screenshots/final_payment_page.png"
    page.screenshot(path=screenshot_path, full_page=True)
    allure.attach.file(screenshot_path, name="Payment Page Amount", attachment_type=allure.attachment_type.PNG)