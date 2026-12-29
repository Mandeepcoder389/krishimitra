-- =====================================================================
-- KrishiMitra AI — Complete Laragon MySQL Database Schema
-- Engine: InnoDB | Charset: utf8mb4 | Collation: utf8mb4_unicode_ci
-- Safe to run repeatedly (CREATE DATABASE/TABLE IF NOT EXISTS).
-- Never drops or overwrites existing tables or data.
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `krishimitra_ai`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `krishimitra_ai`;

SET NAMES utf8mb4;
SET time_zone = '+00:00';

-- 1. Roles
CREATE TABLE IF NOT EXISTS `roles` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(32) NOT NULL,
  `description` VARCHAR(255) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_roles_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Users
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `role_id` INT NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(160) NOT NULL,
  `mobile` VARCHAR(20) DEFAULT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `preferred_language` VARCHAR(5) NOT NULL DEFAULT 'en',
  `state` VARCHAR(80) DEFAULT NULL,
  `district` VARCHAR(80) DEFAULT NULL,
  `village` VARCHAR(120) DEFAULT NULL,
  `avatar_url` VARCHAR(255) DEFAULT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `is_verified` TINYINT(1) NOT NULL DEFAULT 0,
  `theme_preference` VARCHAR(12) NOT NULL DEFAULT 'light',
  `last_login_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_email` (`email`),
  UNIQUE KEY `uq_users_mobile` (`mobile`),
  KEY `idx_users_role_id` (`role_id`),
  KEY `idx_users_is_active` (`is_active`),
  CONSTRAINT `fk_users_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Password Reset Tokens (SHA-256 hashed, single-use, expiring)
CREATE TABLE IF NOT EXISTS `password_reset_tokens` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `token_hash` VARCHAR(64) NOT NULL,
  `expires_at` DATETIME NOT NULL,
  `used_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_reset_token_hash` (`token_hash`),
  KEY `idx_reset_user_id` (`user_id`),
  KEY `idx_reset_expires_at` (`expires_at`),
  CONSTRAINT `fk_reset_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3b. Email Verification OTPs (6-digit SHA-256 hashed, expiring, max 5 attempts)
CREATE TABLE IF NOT EXISTS `email_otps` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `email` VARCHAR(160) NOT NULL,
  `otp_hash` VARCHAR(64) NOT NULL,
  `purpose` VARCHAR(32) NOT NULL DEFAULT 'register',
  `attempts` INT NOT NULL DEFAULT 0,
  `expires_at` DATETIME NOT NULL,
  `used_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_otp_user_id` (`user_id`),
  KEY `idx_otp_email` (`email`),
  KEY `idx_otp_hash` (`otp_hash`),
  KEY `idx_otp_expires_at` (`expires_at`),
  CONSTRAINT `fk_otp_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Farms
CREATE TABLE IF NOT EXISTS `farms` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `name` VARCHAR(120) NOT NULL,
  `location` VARCHAR(160) DEFAULT NULL,
  `state` VARCHAR(80) DEFAULT NULL,
  `district` VARCHAR(80) DEFAULT NULL,
  `area_acres` DECIMAL(10,2) NOT NULL DEFAULT 1.00,
  `soil_type` VARCHAR(60) DEFAULT NULL,
  `irrigation_type` VARCHAR(60) DEFAULT NULL,
  `water_source` VARCHAR(80) DEFAULT NULL,
  `soil_ph` DECIMAL(4,2) DEFAULT NULL,
  `nitrogen` DECIMAL(7,2) DEFAULT NULL,
  `phosphorus` DECIMAL(7,2) DEFAULT NULL,
  `potassium` DECIMAL(7,2) DEFAULT NULL,
  `latitude` DECIMAL(9,6) DEFAULT NULL,
  `longitude` DECIMAL(9,6) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_farms_user_id` (`user_id`),
  CONSTRAINT `fk_farms_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Crops
CREATE TABLE IF NOT EXISTS `crops` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT NOT NULL,
  `crop_name` VARCHAR(100) NOT NULL,
  `variety` VARCHAR(100) DEFAULT NULL,
  `season` VARCHAR(30) NOT NULL DEFAULT 'Kharif',
  `area_acres` DECIMAL(10,2) NOT NULL DEFAULT 0.50,
  `sowing_date` DATE DEFAULT NULL,
  `expected_harvest_date` DATE DEFAULT NULL,
  `growth_stage` VARCHAR(50) NOT NULL DEFAULT 'Vegetative',
  `status` VARCHAR(30) NOT NULL DEFAULT 'growing',
  `expected_yield_kg` DECIMAL(12,2) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_crops_user_id` (`user_id`),
  KEY `idx_crops_farm_id` (`farm_id`),
  KEY `idx_crops_name` (`crop_name`),
  KEY `idx_crops_status` (`status`),
  CONSTRAINT `fk_crops_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_crops_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. AI Disease Scans
CREATE TABLE IF NOT EXISTS `disease_scans` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT DEFAULT NULL,
  `crop_id` INT DEFAULT NULL,
  `image_filename` VARCHAR(255) NOT NULL,
  `plant_part` VARCHAR(50) NOT NULL DEFAULT 'Leaf',
  `status` VARCHAR(30) NOT NULL DEFAULT 'model_unavailable',
  `predicted_label` VARCHAR(160) DEFAULT NULL,
  `confidence` DECIMAL(5,2) DEFAULT NULL,
  `severity` VARCHAR(40) DEFAULT NULL,
  `symptoms` TEXT DEFAULT NULL,
  `treatment_advice` TEXT DEFAULT NULL,
  `prevention_advice` TEXT DEFAULT NULL,
  `image_stats_json` TEXT DEFAULT NULL,
  `model_name` VARCHAR(120) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_disease_user_id` (`user_id`),
  KEY `idx_disease_status` (`status`),
  KEY `idx_disease_created_at` (`created_at`),
  CONSTRAINT `fk_disease_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_disease_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_disease_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. AI Crop Recommendations
CREATE TABLE IF NOT EXISTS `crop_recommendations` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT DEFAULT NULL,
  `nitrogen` DECIMAL(7,2) NOT NULL,
  `phosphorus` DECIMAL(7,2) NOT NULL,
  `potassium` DECIMAL(7,2) NOT NULL,
  `temperature` DECIMAL(5,2) NOT NULL,
  `humidity` DECIMAL(5,2) NOT NULL,
  `ph` DECIMAL(4,2) NOT NULL,
  `rainfall` DECIMAL(7,2) NOT NULL,
  `season` VARCHAR(30) DEFAULT NULL,
  `status` VARCHAR(30) NOT NULL DEFAULT 'completed',
  `recommended_crop` VARCHAR(100) DEFAULT NULL,
  `confidence` DECIMAL(5,2) DEFAULT NULL,
  `alternatives_json` TEXT DEFAULT NULL,
  `model_name` VARCHAR(120) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_croprec_user_id` (`user_id`),
  KEY `idx_croprec_created_at` (`created_at`),
  CONSTRAINT `fk_croprec_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_croprec_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Irrigation Logs
CREATE TABLE IF NOT EXISTS `irrigation_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT NOT NULL,
  `crop_id` INT DEFAULT NULL,
  `irrigation_date` DATE NOT NULL,
  `duration_minutes` INT NOT NULL DEFAULT 30,
  `water_volume_liters` DECIMAL(12,2) DEFAULT NULL,
  `method` VARCHAR(50) NOT NULL DEFAULT 'Drip',
  `soil_moisture_pct` DECIMAL(5,2) DEFAULT NULL,
  `advisory_status` VARCHAR(50) DEFAULT NULL,
  `weather_note` VARCHAR(255) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_irr_user_id` (`user_id`),
  KEY `idx_irr_farm_id` (`farm_id`),
  KEY `idx_irr_date` (`irrigation_date`),
  CONSTRAINT `fk_irr_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_irr_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_irr_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Tasks
CREATE TABLE IF NOT EXISTS `tasks` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT DEFAULT NULL,
  `crop_id` INT DEFAULT NULL,
  `title` VARCHAR(160) NOT NULL,
  `category` VARCHAR(50) NOT NULL DEFAULT 'general',
  `priority` VARCHAR(20) NOT NULL DEFAULT 'medium',
  `due_date` DATE DEFAULT NULL,
  `status` VARCHAR(25) NOT NULL DEFAULT 'pending',
  `description` TEXT DEFAULT NULL,
  `completed_at` DATETIME DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_tasks_user_id` (`user_id`),
  KEY `idx_tasks_due_date` (`due_date`),
  KEY `idx_tasks_status` (`status`),
  CONSTRAINT `fk_tasks_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_tasks_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_tasks_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Calendar Events
CREATE TABLE IF NOT EXISTS `calendar_events` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT DEFAULT NULL,
  `crop_id` INT DEFAULT NULL,
  `title` VARCHAR(160) NOT NULL,
  `event_type` VARCHAR(40) NOT NULL DEFAULT 'field_work',
  `start_date` DATE NOT NULL,
  `end_date` DATE DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_cal_user_id` (`user_id`),
  KEY `idx_cal_start_date` (`start_date`),
  CONSTRAINT `fk_cal_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_cal_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_cal_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Expenses
CREATE TABLE IF NOT EXISTS `expenses` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT DEFAULT NULL,
  `crop_id` INT DEFAULT NULL,
  `category` VARCHAR(50) NOT NULL,
  `title` VARCHAR(160) NOT NULL,
  `amount` DECIMAL(12,2) NOT NULL,
  `expense_date` DATE NOT NULL,
  `payment_method` VARCHAR(40) DEFAULT NULL,
  `vendor` VARCHAR(120) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_exp_user_id` (`user_id`),
  KEY `idx_exp_category` (`category`),
  KEY `idx_exp_date` (`expense_date`),
  CONSTRAINT `fk_exp_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_exp_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE SET NULL,
  CONSTRAINT `fk_exp_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Harvests
CREATE TABLE IF NOT EXISTS `harvests` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `farm_id` INT NOT NULL,
  `crop_id` INT DEFAULT NULL,
  `crop_name` VARCHAR(100) NOT NULL,
  `harvest_date` DATE NOT NULL,
  `quantity_kg` DECIMAL(12,2) NOT NULL,
  `quality_grade` VARCHAR(30) DEFAULT 'Grade A',
  `market_price_per_kg` DECIMAL(10,2) DEFAULT 0.00,
  `total_revenue` DECIMAL(14,2) DEFAULT 0.00,
  `buyer_name` VARCHAR(120) DEFAULT NULL,
  `storage_location` VARCHAR(120) DEFAULT NULL,
  `notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_harv_user_id` (`user_id`),
  KEY `idx_harv_farm_id` (`farm_id`),
  KEY `idx_harv_date` (`harvest_date`),
  CONSTRAINT `fk_harv_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_harv_farm` FOREIGN KEY (`farm_id`) REFERENCES `farms` (`id`) ON DELETE CASCADE,
  CONSTRAINT `fk_harv_crop` FOREIGN KEY (`crop_id`) REFERENCES `crops` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Market Prices
CREATE TABLE IF NOT EXISTS `market_prices` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `commodity` VARCHAR(100) NOT NULL,
  `variety` VARCHAR(100) DEFAULT NULL,
  `market_name` VARCHAR(140) NOT NULL,
  `district` VARCHAR(80) DEFAULT NULL,
  `state` VARCHAR(80) NOT NULL,
  `min_price` DECIMAL(10,2) NOT NULL,
  `max_price` DECIMAL(10,2) NOT NULL,
  `modal_price` DECIMAL(10,2) NOT NULL,
  `unit` VARCHAR(30) NOT NULL DEFAULT '₹/Quintal',
  `price_date` DATE NOT NULL,
  `source` VARCHAR(80) NOT NULL DEFAULT 'agmarknet',
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_mkt_commodity` (`commodity`),
  KEY `idx_mkt_state` (`state`),
  KEY `idx_mkt_district` (`district`),
  KEY `idx_mkt_date` (`price_date`),
  KEY `idx_mkt_is_demo` (`is_demo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Weather Snapshots
CREATE TABLE IF NOT EXISTS `weather_snapshots` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT DEFAULT NULL,
  `location_query` VARCHAR(140) NOT NULL,
  `city` VARCHAR(100) DEFAULT NULL,
  `country` VARCHAR(20) DEFAULT NULL,
  `temperature_c` DECIMAL(5,2) DEFAULT NULL,
  `feels_like_c` DECIMAL(5,2) DEFAULT NULL,
  `humidity` INT DEFAULT NULL,
  `wind_speed` DECIMAL(6,2) DEFAULT NULL,
  `rainfall_mm` DECIMAL(6,2) DEFAULT NULL,
  `condition_main` VARCHAR(60) DEFAULT NULL,
  `condition_desc` VARCHAR(140) DEFAULT NULL,
  `icon_code` VARCHAR(20) DEFAULT NULL,
  `raw_json` TEXT DEFAULT NULL,
  `fetched_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_weather_location` (`location_query`),
  KEY `idx_weather_fetched_at` (`fetched_at`),
  CONSTRAINT `fk_weather_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Multilingual Assistant Messages
CREATE TABLE IF NOT EXISTS `assistant_messages` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `session_id` VARCHAR(64) NOT NULL DEFAULT 'default',
  `role` VARCHAR(20) NOT NULL,
  `language` VARCHAR(5) NOT NULL DEFAULT 'en',
  `content` TEXT NOT NULL,
  `input_mode` VARCHAR(15) NOT NULL DEFAULT 'text',
  `provider` VARCHAR(60) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_asst_user_id` (`user_id`),
  KEY `idx_asst_session_id` (`session_id`),
  KEY `idx_asst_created_at` (`created_at`),
  CONSTRAINT `fk_asst_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Notifications
CREATE TABLE IF NOT EXISTS `notifications` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `title` VARCHAR(160) NOT NULL,
  `message` TEXT NOT NULL,
  `level` VARCHAR(20) NOT NULL DEFAULT 'info',
  `category` VARCHAR(40) NOT NULL DEFAULT 'system',
  `link_url` VARCHAR(255) DEFAULT NULL,
  `is_read` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_notif_user_id` (`user_id`),
  KEY `idx_notif_is_read` (`is_read`),
  KEY `idx_notif_created_at` (`created_at`),
  CONSTRAINT `fk_notif_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. Agricultural Resources
CREATE TABLE IF NOT EXISTS `resources` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `title` VARCHAR(180) NOT NULL,
  `slug` VARCHAR(200) NOT NULL,
  `category` VARCHAR(60) NOT NULL,
  `language` VARCHAR(5) NOT NULL DEFAULT 'en',
  `summary` VARCHAR(350) NOT NULL,
  `content` TEXT NOT NULL,
  `author` VARCHAR(120) DEFAULT 'KrishiMitra Editorial Desk',
  `image_url` VARCHAR(255) DEFAULT NULL,
  `is_published` TINYINT(1) NOT NULL DEFAULT 1,
  `created_by` INT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_resources_slug` (`slug`),
  KEY `idx_resources_category` (`category`),
  KEY `idx_resources_published` (`is_published`),
  CONSTRAINT `fk_resources_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. Contact Messages
CREATE TABLE IF NOT EXISTS `contact_messages` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(120) NOT NULL,
  `email` VARCHAR(160) NOT NULL,
  `phone` VARCHAR(25) DEFAULT NULL,
  `subject` VARCHAR(180) NOT NULL,
  `message` TEXT NOT NULL,
  `status` VARCHAR(25) NOT NULL DEFAULT 'new',
  `admin_notes` TEXT DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_contact_status` (`status`),
  KEY `idx_contact_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. System Settings
CREATE TABLE IF NOT EXISTS `system_settings` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `setting_key` VARCHAR(100) NOT NULL,
  `setting_value` TEXT DEFAULT NULL,
  `setting_group` VARCHAR(50) NOT NULL DEFAULT 'general',
  `description` VARCHAR(255) DEFAULT NULL,
  `is_secret` TINYINT(1) NOT NULL DEFAULT 0,
  `updated_by` INT DEFAULT NULL,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_settings_key` (`setting_key`),
  KEY `idx_settings_group` (`setting_group`),
  CONSTRAINT `fk_settings_updater` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. Audit Logs
CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT DEFAULT NULL,
  `action` VARCHAR(80) NOT NULL,
  `target_type` VARCHAR(60) DEFAULT NULL,
  `target_id` VARCHAR(60) DEFAULT NULL,
  `details` TEXT DEFAULT NULL,
  `ip_address` VARCHAR(45) DEFAULT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_audit_user_id` (`user_id`),
  KEY `idx_audit_action` (`action`),
  KEY `idx_audit_created_at` (`created_at`),
  CONSTRAINT `fk_audit_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
