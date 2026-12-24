-- 001-create-tables.sql : the tables of the shared login service (auth_db). SQL Server 2019 or later.
-- Run once, as an administrator:  sqlcmd -S 127.0.0.1,1433 -E -b -d auth_db -i 001-create-tables.sql
SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
GO
ALTER DATABASE CURRENT SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
GO
-- one row per person. Upper and lower case make no difference in a username or an e-mail address
CREATE TABLE dbo.accounts (
  id            BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT pk_accounts PRIMARY KEY,
  username      NVARCHAR(100) COLLATE Latin1_General_100_CI_AS_SC NOT NULL CONSTRAINT uq_accounts_username UNIQUE,
  name          NVARCHAR(200) NOT NULL,
  email         NVARCHAR(254) COLLATE Latin1_General_100_CI_AS_SC NOT NULL CONSTRAINT uq_accounts_email UNIQUE,
  status        NVARCHAR(10) NOT NULL CONSTRAINT ck_accounts_status CHECK (status IN (N'INVITED', N'ACTIVE', N'DISABLED')),
  password_hash NVARCHAR(600) NULL,
  created_at    DATETIME2(3) NOT NULL CONSTRAINT df_accounts_created DEFAULT SYSUTCDATETIME(),
  updated_at    DATETIME2(3) NOT NULL CONSTRAINT df_accounts_updated DEFAULT SYSUTCDATETIME(),
  last_sign_in  DATETIME2(3) NULL
);
-- the apps that may ask this service. Only a hash of an app's token is kept
CREATE TABLE dbo.apps (
  name       NVARCHAR(40) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT pk_apps PRIMARY KEY,
  title      NVARCHAR(100) NOT NULL,
  token_hash CHAR(64) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT uq_apps_token UNIQUE,
  created_at DATETIME2(3) NOT NULL CONSTRAINT df_apps_created DEFAULT SYSUTCDATETIME()
);
-- who may open which app. What a person may do inside an app is kept by that app
CREATE TABLE dbo.app_access (
  account_id BIGINT NOT NULL CONSTRAINT fk_access_account REFERENCES dbo.accounts (id) ON DELETE CASCADE,
  app        NVARCHAR(40) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT fk_access_app REFERENCES dbo.apps (name) ON DELETE CASCADE,
  created_at DATETIME2(3) NOT NULL CONSTRAINT df_access_created DEFAULT SYSUTCDATETIME(),
  CONSTRAINT pk_app_access PRIMARY KEY (account_id, app)
);
CREATE INDEX ix_app_access_app ON dbo.app_access (app);
-- wrong passwords in a row, for any name that was typed, also one that does not exist
CREATE TABLE dbo.login_attempts (
  username     NVARCHAR(100) COLLATE Latin1_General_100_CI_AS_SC NOT NULL CONSTRAINT pk_login_attempts PRIMARY KEY,
  failed       INT NOT NULL,
  locked_until DATETIME2(3) NULL,
  last_at      DATETIME2(3) NOT NULL
);
-- one-time codes of a sign-in (60 seconds, one use, one app): only the hash
CREATE TABLE dbo.login_codes (
  code_hash  CHAR(64) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT pk_login_codes PRIMARY KEY,
  account_id BIGINT NOT NULL CONSTRAINT fk_codes_account REFERENCES dbo.accounts (id) ON DELETE CASCADE,
  app        NVARCHAR(40) COLLATE Latin1_General_100_BIN2 NOT NULL,
  expires_at DATETIME2(3) NOT NULL
);
-- links to set a password (72 hours, one use): only the hash. A new one takes the place of the old one
CREATE TABLE dbo.password_links (
  account_id BIGINT NOT NULL CONSTRAINT pk_password_links PRIMARY KEY CONSTRAINT fk_links_account REFERENCES dbo.accounts (id) ON DELETE CASCADE,
  token_hash CHAR(64) COLLATE Latin1_General_100_BIN2 NOT NULL CONSTRAINT uq_links_token UNIQUE,
  app        NVARCHAR(40) COLLATE Latin1_General_100_BIN2 NOT NULL,
  expires_at DATETIME2(3) NOT NULL,
  mail       NVARCHAR(20) NOT NULL CONSTRAINT df_links_mail DEFAULT N'SENDING'
);
-- what happened: sign-ins, failures, locks, exchanges, accounts made, invited, activated, given or refused access
CREATE TABLE dbo.audit_log (
  id         BIGINT IDENTITY(1,1) NOT NULL CONSTRAINT pk_audit_log PRIMARY KEY,
  at         DATETIME2(3) NOT NULL CONSTRAINT df_audit_at DEFAULT SYSUTCDATETIME(),
  event      NVARCHAR(40) NOT NULL,
  account_id BIGINT NULL,
  app        NVARCHAR(40) NULL,
  by_whom    NVARCHAR(200) NULL,
  address    NVARCHAR(64) NULL,
  detail     NVARCHAR(400) NULL
);
CREATE INDEX ix_audit_account ON dbo.audit_log (account_id, id);
GO
PRINT 'The tables of the login service are made.';
GO
