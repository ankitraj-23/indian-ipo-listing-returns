-- Local SQLite schema adapted from the workbench migrations.
CREATE TABLE `companies` (
	`id` text PRIMARY KEY NOT NULL,
	`name` text NOT NULL
);

CREATE TABLE `dataset_state` (
	`id` text PRIMARY KEY NOT NULL,
	`value` text NOT NULL
);

CREATE TABLE `financials` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`period_end` text,
	`revenue` real,
	`pat` real,
	`assets` real,
	`net_worth` real,
	`borrowing` real,
	`ebitda` real,
	`roe` real,
	`roce` real,
	`debt_equity` real,
	`eps_pre` real,
	`eps_post` real,
	`source_row_id` text NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE TABLE `issue_organisations` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`organisation_id` text NOT NULL,
	`role` text NOT NULL,
	`source_row_id` text NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`organisation_id`) REFERENCES `organisations`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE INDEX `idx_links_lookup` ON `issue_organisations` (`organisation_id`,`role`,`issue_id`);
CREATE TABLE `issues` (
	`id` text PRIMARY KEY NOT NULL,
	`company_id` text NOT NULL,
	`isin` text,
	`category` text,
	`industry` text,
	`state` text,
	`issue_type` text NOT NULL,
	`pricing_method` text,
	`sale_type` text,
	`opening_date` text,
	`closing_date` text,
	`listing_date` text,
	`issue_price` real,
	`issue_size` real,
	`fresh_issue` real,
	`ofs` real,
	`nse_symbol` text,
	`bse_code` text,
	`status` text NOT NULL,
	`source_row_id` text,
	FOREIGN KEY (`company_id`) REFERENCES `companies`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE INDEX `idx_issues_opening` ON `issues` (`opening_date`);
CREATE TABLE `manual_mappings` (
	`id` text PRIMARY KEY NOT NULL,
	`source_row_id` text NOT NULL,
	`issue_id` text NOT NULL,
	`evidence` text NOT NULL,
	`reviewer` text NOT NULL,
	`reviewed_at` text NOT NULL,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE TABLE `organisations` (
	`id` text PRIMARY KEY NOT NULL,
	`name` text NOT NULL,
	`normalised_name` text NOT NULL
);

CREATE TABLE `performance` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`listing_open` real,
	`listing_close` real,
	`listing_high` real,
	`listing_low` real,
	`volume` integer,
	`opening_gain` real,
	`closing_gain` real,
	`reported_closing_gain` real,
	`market_gain` real,
	`market_as_of` text,
	`source_row_id` text NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE TABLE `quality_items` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text,
	`source_row_id` text,
	`severity` text NOT NULL,
	`code` text NOT NULL,
	`message` text NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE TABLE `source_files` (
	`id` text PRIMARY KEY NOT NULL,
	`name` text NOT NULL,
	`kind` text NOT NULL,
	`period` text NOT NULL,
	`url` text NOT NULL,
	`sha256` text NOT NULL,
	`rows` integer NOT NULL,
	`status` text NOT NULL
);

CREATE TABLE `source_rows` (
	`id` text PRIMARY KEY NOT NULL,
	`source_id` text NOT NULL,
	`sheet` text NOT NULL,
	`row_number` integer NOT NULL,
	`issue_id` text,
	`payload` text NOT NULL,
	`status` text NOT NULL,
	FOREIGN KEY (`source_id`) REFERENCES `source_files`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action
);

CREATE INDEX `idx_sources_issue` ON `source_rows` (`issue_id`);
CREATE INDEX `idx_sources_file` ON `source_rows` (`source_id`);
CREATE TABLE `subscriptions` (
	`id` text PRIMARY KEY NOT NULL,
	`issue_id` text NOT NULL,
	`total` real,
	`qib` real,
	`qib_ex_anchor` real,
	`anchor` real,
	`nii` real,
	`bnii` real,
	`snii` real,
	`retail` real,
	`applications` integer,
	`source_row_id` text NOT NULL,
	FOREIGN KEY (`issue_id`) REFERENCES `issues`(`id`) ON UPDATE no action ON DELETE no action,
	FOREIGN KEY (`source_row_id`) REFERENCES `source_rows`(`id`) ON UPDATE no action ON DELETE no action
);
CREATE INDEX `idx_links_issue` ON `issue_organisations` (`issue_id`,`role`);
PRAGMA user_version = 1;
