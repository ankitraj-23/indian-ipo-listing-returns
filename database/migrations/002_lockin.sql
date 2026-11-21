-- Schema version 2: supplemental lock-in inputs loaded with `python -m ipo_db import-lockin`.
-- Vendor research tables from version 1 are unchanged. Each supplemental row keeps the
-- input file, CSV row number and per-row source it came from.
CREATE TABLE `input_files` (
	`id` text PRIMARY KEY NOT NULL,
	`kind` text NOT NULL,
	`name` text NOT NULL,
	`sha256` text NOT NULL,
	`rows` integer NOT NULL
);

CREATE TABLE `lockin_events` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`event` text NOT NULL CHECK (`event` IN ('anchor_30d', 'anchor_90d')),
	`status` text NOT NULL CHECK (`status` IN ('confirmed', 'not_applicable')),
	`expiry_date` text,
	`source` text NOT NULL,
	`input_file_id` text NOT NULL,
	`row_number` integer NOT NULL,
	CHECK ((`status` = 'confirmed') = (`expiry_date` IS NOT NULL)),
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`input_file_id`) REFERENCES `input_files`(`id`) ON UPDATE no action ON DELETE no action
);
CREATE UNIQUE INDEX `idx_lockin_events_key` ON `lockin_events` (`issue_id`, `event`);

CREATE TABLE `daily_prices` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`exchange` text NOT NULL,
	`price_basis` text NOT NULL,
	`trade_date` text NOT NULL,
	`close` real NOT NULL CHECK (`close` > 0),
	`volume` integer NOT NULL CHECK (`volume` >= 0),
	`isin` text,
	`nse_symbol` text,
	`bse_code` text,
	`source` text NOT NULL,
	`input_file_id` text NOT NULL,
	`row_number` integer NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`input_file_id`) REFERENCES `input_files`(`id`) ON UPDATE no action ON DELETE no action
);
CREATE UNIQUE INDEX `idx_daily_prices_key` ON `daily_prices` (`issue_id`, `exchange`, `price_basis`, `trade_date`);

CREATE TABLE `exchange_sessions` (
	`id` text PRIMARY KEY NOT NULL,
	`exchange` text NOT NULL,
	`session_date` text NOT NULL,
	`source` text NOT NULL,
	`input_file_id` text NOT NULL,
	`row_number` integer NOT NULL,
	FOREIGN KEY (`input_file_id`) REFERENCES `input_files`(`id`) ON UPDATE no action ON DELETE no action
);
CREATE UNIQUE INDEX `idx_exchange_sessions_key` ON `exchange_sessions` (`exchange`, `session_date`);

CREATE TABLE `session_coverage` (
	`id` text PRIMARY KEY NOT NULL,
	`exchange` text NOT NULL,
	`start_date` text NOT NULL,
	`end_date` text NOT NULL,
	`source` text NOT NULL,
	`input_file_id` text NOT NULL,
	`row_number` integer NOT NULL,
	CHECK (`start_date` <= `end_date`),
	FOREIGN KEY (`input_file_id`) REFERENCES `input_files`(`id`) ON UPDATE no action ON DELETE no action
);
CREATE UNIQUE INDEX `idx_session_coverage_key` ON `session_coverage` (`exchange`, `start_date`, `end_date`);
PRAGMA user_version = 2;
