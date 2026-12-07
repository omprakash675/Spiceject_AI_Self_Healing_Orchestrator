@spicejet_suite
Feature: Agentic Self-Healing SpiceJet End-to-End Flight Booking Suite

@round_trip_booking @agentic_ai
Scenario Outline: Search dynamic round trip, self-heal broken locators via CoT, and get final payment amount
    Given I navigate to the SpiceJet homepage and handle popups
    When I demonstrate Mouse Hover, Dropdown, and Window Handling on the homepage
    And I demonstrate Alerts, Iframes, File Upload, Download, and Authentication handling
    When I select Round Trip and enter origin "<origin>" and destination "<destination>" using keyboard actions
    And I select departure date "<dep_date>" and return date "<ret_date>"
    And I search for flights and select the least costed flight
    And I enter dummy passenger details "<title>", "<firstname>", "<lastname>", "<phone>", "<email>", "<city>"
    Then I proceed to the payment page, print the final amount, and capture a screenshot

    Examples:
    | origin | destination | dep_date        | ret_date        | title | firstname | lastname | phone      | email              | city   |
    | DEL    | BOM         | 10 October 2026 | 25 October 2026 | Mr    | Rahul     | Sharma   | 9876543210 | rahul.test@abc.com | Mumbai |


@round_trip_booking_single @agentic_ai
Scenario Outline: Search dynamic round trip, self-heal broken locators via CoT, and get final payment amount
    Given I navigate to the SpiceJet homepage and handle popups
    When I select Round Trip and enter origin "<origin>" and destination "<destination>" using keyboard actions
    And I select departure date "<dep_date>" and return date "<ret_date>"
    And I search for flights and select the least costed flight
    And I enter dummy passenger details "<title>", "<firstname>", "<lastname>", "<phone>", "<email>", "<city>"
    Then I proceed to the payment page, print the final amount, and capture a screenshot

    Examples:
    | origin | destination | dep_date        | ret_date        | title | firstname | lastname | phone      | email              | city   |
    | DEL    | BOM         | 10 October 2026 | 25 October 2026 | Mr    | Rahul     | Sharma   | 9876543210 | rahul.test@abc.com | Mumbai |