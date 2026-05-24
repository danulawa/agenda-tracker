# Live Agenda Tracker

A premium, highly-responsive web application designed to track live agenda schedules. Implemented using a **Flask (Python)** backend, and a premium **HTML / Tailwind CSS / Vanilla JS** glassmorphic frontend. 

It supports **Automatic Sync Mode** (aligning active items with system clock times) and **Manual Override Mode** (allowing admins to manually step forward/backward or force specific sessions live).

## Key Features

- **User Live View**: Real-time polling with countdown clock and custom SVG progress ring.
- **Admin Command Center**: Locking dashboard controls, toggles, forward/backward steppers, and quick-activation grids.
- **Database CRUD**: Standard table representation with slide-over editor cards and input validations.
- **Dual Authentication**: Integrated Supabase Auth supporting standard passwords and Google Single Sign-On (SSO).
- **Clean Theme Variables**: Full-featured `:root` CSS HSL variables supporting customizable color spaces.

---

## Part 1: Local Development Setup

To run this application locally on your Mac, follow these steps:

### 1. Database Setup
Ensure you have a local PostgreSQL instance running. 
1. Connect to your database server and execute the initialization script to establish the `agendatrack` schema, table definitions, and relative sample data:
   ```bash
   psql -U postgres -d your_local_db -f schema.sql
   ```

### 2. Python Environment Setup
1. Open your terminal in the project directory and create a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
2. Install the required backend dependencies:
   ```bash
   pip install -r requirements.txt
   ```

### 3. Configure Environment Variables
1. Copy the template env file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill in the values:
   - For **local development database**, use your PostgreSQL connection string:
     `DATABASE_URL=postgresql://username:password@localhost:5432/your_database`
   - For **Supabase Authentication**: If you do not have a Supabase project set up yet, you can leave `SUPABASE_URL` and `SUPABASE_ANON_KEY` blank in `.env`. The application will detect this and automatically launch an elegant **Local Mock Auth Mode** (using `admin@agendatrack.local` and `admin123` password) so you can test all features instantly!
   - Once your Supabase cloud project is ready, paste your **Project URL** and **Anon API Key** to switch to live authentication.

### 4. Run the Local Development Server
1. Launch the Flask development execution framework:
   ```bash
   python3 -m api.index
   ```
2. Open your browser and navigate to `http://127.0.0.1:5000` to see the live system!

---

## Part 2: Personal GitHub Repository Setup

To host your project files on your personal GitHub, run these commands in your local repository folder:

1. **Initialize Git & Add Files**:
   ```bash
   git init
   # Create a standard .gitignore to exclude virtual environments and secrets
   echo "venv/" >> .gitignore
   echo ".env" >> .gitignore
   echo "__pycache__/" >> .gitignore
   echo "*.pyc" >> .gitignore
   
   git add .
   git commit -m "feat: initial commit of premium live agenda tracker"
   ```

2. **Publish to GitHub**:
   Go to [GitHub](https://github.com), create a new **public or private repository** named `agenda-tracker` (do not initialize with README or gitignore), and copy the remote URL.
   ```bash
   git branch -M main
   git remote add origin https://github.com/your-username/agenda-tracker.git
   git push -u origin main
   ```

---

## Part 3: Supabase Production Database Setup

1. **Create a Supabase Project**:
   Sign in to your [Supabase Dashboard](https://supabase.com) and click **New Project**.
2. **Execute Database Setup**:
   - In the left sidebar, navigate to the **SQL Editor**.
   - Click **New Query**, paste the contents of `schema.sql`, and click **Run**. This constructs your `agendatrack` custom schema, table indexes, and seeds dynamic sample records.
3. **Configure Google OAuth (Optional)**:
   - Go to **Authentication > Providers** in the Supabase Dashboard, locate **Google**, and enable it.
   - Input your Client ID and Client Secret (obtained from your Google Developer Console).
   - Under redirect URLs, add your local host `http://localhost:5000/admin` and your Vercel production deployment URL (e.g. `https://your-app.vercel.app/admin`).

---

## Part 4: Deploying to Vercel

Vercel provides native out-of-the-box support for Python Serverless Functions configured using our `vercel.json` routing rules.

### Option A: Deploy via Vercel GitHub Integration (Recommended)
1. Go to [Vercel Dashboard](https://vercel.com) and click **Add New > Project**.
2. Import your GitHub repository (`agenda-tracker`).
3. **Crucial: Environment Variables Configuration**
   Expand the **Environment Variables** panel and add the following keys:
   - `DATABASE_URL`: Your Supabase transaction pooler database connection string (e.g. `postgresql://postgres.xxx:pass@aws-0-us-east-1.pooler.supabase.com:5432/postgres?options=-c%20search_path%3Dagendatrack`).
   - `SUPABASE_URL`: Your Supabase Project API URL.
   - `SUPABASE_ANON_KEY`: Your Supabase Project API Client Key.
   - `SECRET_KEY`: A secure random password string for Flask session cookies.
   - `FLASK_ENV`: Set to `production`.
4. Click **Deploy**. Vercel will build the serverless package and make your Live Tracker accessible to the world!

### Option B: Deploy via Vercel CLI
If you prefer running commands, execute this in your terminal:
1. Install Vercel CLI globally:
   ```bash
   npm install -g vercel
   ```
2. Log in and link your project:
   ```bash
   vercel login
   vercel link
   ```
3. Set your production environmental variables in the Vercel Dashboard dashboard or via `vercel env add`.
4. Run production deployment:
   ```bash
   vercel --prod
   ```
