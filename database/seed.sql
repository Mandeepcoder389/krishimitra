-- =====================================================================
-- KrishiMitra AI — Optional Development Reference Seed Data
-- Contains NO hardcoded passwords or user accounts.
-- Create an administrator account securely using:
--   flask create-admin
-- Demonstration market rows are explicitly marked is_demo = 1.
-- =====================================================================

USE `krishimitra_ai`;

INSERT IGNORE INTO `roles` (`name`, `description`) VALUES
  ('farmer', 'Standard farmer account with private farm workspace and AI advisory access'),
  ('admin', 'Platform administrator with user, content, settings, and system oversight access');

INSERT IGNORE INTO `system_settings` (`setting_key`, `setting_value`, `setting_group`, `description`, `is_secret`) VALUES
  ('site_name', 'KrishiMitra', 'general', 'Public brand title shown across the platform', 0),
  ('support_email', 'support@krishimitra.local', 'general', 'Public contact email displayed on the website', 0),
  ('default_language', 'en', 'localization', 'Default interface language (en, bn, hi)', 0),
  ('default_weather_city', 'Kolkata, IN', 'integrations', 'Default location used when user location is unset', 0),
  ('allow_registration', '1', 'security', 'Allow new farmer self-registration (1=Yes, 0=No)', 0),
  ('maintenance_note', '', 'general', 'Optional banner announcement shown to logged-in users', 0);

INSERT IGNORE INTO `resources` (`title`, `slug`, `category`, `language`, `summary`, `content`, `author`, `image_url`, `is_published`) VALUES
  (
    'Managing Soil pH and NPK Balance Before Kharif Sowing',
    'managing-soil-ph-and-npk-balance-before-kharif',
    'Soil Health',
    'en',
    'Practical guidance on collecting representative soil samples, reading NPK test cards, and correcting acidic or alkaline plots ahead of monsoon sowing.',
    'Healthy yields begin months before the first seed enters the furrow. Collect 8 to 10 soil sub-samples per plot in a zig-zag pattern from 15 cm depth, mix thoroughly in a clean bucket, and shade-dry before sending to your nearest Krishi Vigyan Kendra (KVK).\n\nIdeal pH for most cereals and vegetables lies between 6.0 and 7.2. Strongly acidic soils (pH below 5.5) lock up phosphorus and benefit from measured agricultural lime application well before sowing. Alkaline soils respond well to gypsum combined with organic farmyard manure or green manuring with dhaincha.\n\nSplit nitrogen applications (basal, active tillering, and panicle initiation) dramatically cut leaching losses during heavy monsoon showers and keep grain fill consistent.',
    'KrishiMitra Agronomy Desk',
    '/static/images/soil-care.jpg',
    1
  ),
  (
    'Drip Irrigation Scheduling to Cut Water Loss by Up to 40%',
    'drip-irrigation-scheduling-water-savings',
    'Irrigation',
    'en',
    'How to combine root-zone soil moisture checks with local rainfall forecasts so every litre reaches the active root zone.',
    'Over-irrigation is just as costly as moisture stress: waterlogged pores suffocate roots, accelerate fungal blight, and wash soluble nitrogen below the root zone.\n\nSchedule drip cycles early in the morning before evaporation spikes. Check soil moisture 15 cm beneath the emitter by hand—if the soil still forms a firm ribbon, delay irrigation by 24 hours. Pair manual checks with short-range weather alerts: if more than 10 mm of rain is forecast within the next 24 hours, suspend scheduled irrigation.\n\nFlush mainlines and lateral filters every fortnight and keep pressure gauges calibrated so tail-end rows receive the same discharge as head-end rows.',
    'KrishiMitra Water Advisory',
    '/static/images/hero-farm.jpg',
    1
  ),
  (
    'Early Recognition of Foliar Blight, Rust, and Leaf Spot',
    'early-recognition-foliar-blight-rust-leaf-spot',
    'Crop Protection',
    'en',
    'A field scouting routine for identifying early stress symptoms in paddy, wheat, tomato, and potato before outbreaks spread.',
    'Walk your plots at least twice a week in the morning, paying special attention to low-lying corners and dense canopy patches where dew lingers longest.\n\nCapture clear, close-up photographs of affected leaves in diffuse daylight against a plain background. Record whether spots carry yellow halos, powdery spores, or concentric rings, and note whether older lower leaves or tender young shoots show damage first.\n\nAlways adopt Integrated Pest Management (IPM): remove severely infected debris, maintain recommended plant spacing for airflow, rotate non-host crops between seasons, and consult an accredited agronomist or KVK officer before applying fungicides or pesticides.',
    'KrishiMitra Plant Health Team',
    '/static/images/disease-leaf.jpg',
    1
  ),
  (
    'Timing Mandi Sales Using Modal Price Spreads and Grading',
    'timing-mandi-sales-modal-price-spreads',
    'Market Intelligence',
    'en',
    'Why cleaning, moisture control, and comparing minimum-to-modal mandi spreads routinely improves farm-gate realization.',
    'The gap between minimum and maximum auction prices in a single mandi often reflects moisture content, foreign matter, and grading uniformity rather than crop variety alone.\n\nBefore bagging harvest produce, dry grains to safe storage moisture (12–14% for paddy and wheat) and sieve out chaff and broken kernels. Compare modal prices across two or three nearby mandis along with transport costs before choosing a sale day.\n\nStore graded lots in dry, elevated jute sacks away from damp walls when short-term post-harvest gluts depress local rates.',
    'KrishiMitra Market Research',
    '/static/images/mandi-harvest.jpg',
    1
  );

-- Clearly labelled demonstration market reference rows (is_demo = 1)
-- Real live rates are fetched via Data.gov.in Agmarknet API when MARKET_API_KEY is configured.
INSERT INTO `market_prices` (`commodity`, `variety`, `market_name`, `district`, `state`, `min_price`, `max_price`, `modal_price`, `unit`, `price_date`, `source`, `is_demo`)
SELECT * FROM (
  SELECT 'Wheat' AS commodity, 'Lokwan' AS variety, 'Burdwan Krishi Mandi' AS market_name, 'Purba Bardhaman' AS district, 'West Bengal' AS state, 2320.00 AS min_price, 2480.00 AS max_price, 2410.00 AS modal_price, '₹/Quintal' AS unit, CURDATE() AS price_date, 'demo_reference' AS source, 1 AS is_demo
  UNION ALL SELECT 'Paddy (Common)', 'Swarna', 'Memari Mandi', 'Purba Bardhaman', 'West Bengal', 2180.00, 2340.00, 2275.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Potato', 'Jyoti', 'Tarakeswar Market', 'Hooghly', 'West Bengal', 1120.00, 1460.00, 1310.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Mustard', 'Yellow', 'Krishnanagar Mandi', 'Nadia', 'West Bengal', 5400.00, 5850.00, 5650.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Tomato', 'Hybrid', 'Nashik Mandi', 'Nashik', 'Maharashtra', 1400.00, 2100.00, 1780.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Onion', 'Red', 'Lasalgaon APMC', 'Nashik', 'Maharashtra', 1650.00, 2380.00, 2050.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Wheat', 'HD-2967', 'Khanna Grain Market', 'Ludhiana', 'Punjab', 2380.00, 2550.00, 2475.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Rice (Basmati)', '1121', 'Karnal Grain Market', 'Karnal', 'Haryana', 4100.00, 4650.00, 4420.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Cotton', 'Long Staple', 'Rajkot APMC', 'Rajkot', 'Gujarat', 6850.00, 7420.00, 7180.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
  UNION ALL SELECT 'Soybean', 'Yellow', 'Indore Mandi', 'Indore', 'Madhya Pradesh', 4250.00, 4680.00, 4490.00, '₹/Quintal', CURDATE(), 'demo_reference', 1
) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM `market_prices` LIMIT 1);
