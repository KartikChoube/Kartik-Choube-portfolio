// ===== CONFIGURATION =====
const CONFIG = {
    API_BASE_URL: window.location.hostname === 'localhost' 
        ? 'http://localhost:5000/api' 
        : 'https://your-backend-url.com/api',
    
    // Contact form settings
    EMAIL_SERVICE: {
        enabled: true,
        endpoint: '/contact'
    },
    
    // Daily Coding Tracker
    TRACKER: {
        storageKey: 'kartik_portfolio_tracker',
        autoSave: true,
        demoMode: true // Set to false when backend is connected
    }
};

// ===== GLOBAL STATE =====
let AppState = {
    currentTheme: localStorage.getItem('theme') || 'dark',
    trackerData: {
        tasks: [],
        streak: 0,
        history: []
    },
    isMobileMenuOpen: false,
    contactForm: {
        isSubmitting: false
    }
};

// ===== DOM ELEMENTS =====
const DOM = {
    // Theme
    body: document.body,
    themeToggle: document.getElementById('themeToggle'),
    
    // Navigation
    navMenu: document.querySelector('.nav-menu'),
    mobileMenuBtn: document.querySelector('.mobile-menu-btn'),
    navLinks: document.querySelectorAll('.nav-link'),
    backToTop: document.getElementById('backToTop'),
    
    // Typewriter
    typewriterElement: document.getElementById('typewriter'),
    
    // Daily Coding Tracker
    taskInput: document.getElementById('task-input'),
    addTaskBtn: document.getElementById('add-task-btn'),
    markCompleteBtn: document.getElementById('mark-complete-btn'),
    tasksList: document.getElementById('tasks-list'),
    historyList: document.getElementById('history-list'),
    quickTaskBtns: document.querySelectorAll('.quick-task-btn'),
    historyRange: document.getElementById('history-range'),
    exportDataBtn: document.getElementById('export-data-btn'),
    
    // Contact Form
    contactForm: document.getElementById('contact-form'),
    formStatus: document.getElementById('form-status'),
    submitBtn: document.querySelector('.submit-btn'),
    
    // Toast
    toast: document.getElementById('notificationToast'),
    toastMessage: document.querySelector('.toast-message'),
    
    // Loader
    loader: document.querySelector('.loader')
};

// ===== INITIALIZATION =====
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

async function initializeApp() {
    try {
        // Initialize components
        initializeTheme();
        initializeTypewriter();
        initializeNavigation();
        initializeParticles();
        initializeAOS();
        initializeDailyCodingTracker();
        initializeContactForm();
        initializeProjectFilter();
        initializeProgressChart();
        initializeBackToTop();
        initializeScrollSpy();
        
        // Load initial data
        await loadInitialData();
        
        // Hide loader after everything is initialized
        setTimeout(() => {
            DOM.loader.classList.add('loaded');
            setTimeout(() => {
                DOM.loader.style.display = 'none';
            }, 500);
        }, 1000);
        
        console.log('Portfolio initialized successfully!');
    } catch (error) {
        console.error('Initialization error:', error);
        showToast('Failed to initialize application', 'error');
    }
}

// ===== THEME MANAGEMENT =====
function initializeTheme() {
    // Set initial theme
    DOM.body.setAttribute('data-theme', AppState.currentTheme);
    updateThemeIcon();
    
    // Theme toggle event
    DOM.themeToggle.addEventListener('click', toggleTheme);
    
    // Check system preference
    if (AppState.currentTheme === 'system') {
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        AppState.currentTheme = prefersDark ? 'dark' : 'light';
        DOM.body.setAttribute('data-theme', AppState.currentTheme);
    }
}

function toggleTheme() {
    AppState.currentTheme = AppState.currentTheme === 'dark' ? 'light' : 'dark';
    DOM.body.setAttribute('data-theme', AppState.currentTheme);
    localStorage.setItem('theme', AppState.currentTheme);
    updateThemeIcon();
    showToast(`Theme changed to ${AppState.currentTheme} mode`);
}

function updateThemeIcon() {
    const icon = DOM.themeToggle.querySelector('i');
    icon.className = AppState.currentTheme === 'dark' ? 'fas fa-moon' : 'fas fa-sun';
}

// ===== TYPEWRITER EFFECT =====
function initializeTypewriter() {
    if (!DOM.typewriterElement) return;
    
    const words = [
        'Software Engineer',
        'Python Developer',
        'Backend Specialist',
        'AI Enthusiast',
        'Problem Solver',
        'Tech Innovator'
    ];
    
    let currentWordIndex = 0;
    let currentCharIndex = 0;
    let isDeleting = false;
    let typingSpeed = 100;
    
    function type() {
        const currentWord = words[currentWordIndex];
        
        if (isDeleting) {
            // Deleting text
            DOM.typewriterElement.textContent = currentWord.substring(0, currentCharIndex - 1);
            currentCharIndex--;
            typingSpeed = 50;
        } else {
            // Typing text
            DOM.typewriterElement.textContent = currentWord.substring(0, currentCharIndex + 1);
            currentCharIndex++;
            typingSpeed = 100;
        }
        
        // Check if word is complete
        if (!isDeleting && currentCharIndex === currentWord.length) {
            // Pause at end of word
            typingSpeed = 1500;
            isDeleting = true;
        } else if (isDeleting && currentCharIndex === 0) {
            // Move to next word
            isDeleting = false;
            currentWordIndex = (currentWordIndex + 1) % words.length;
            typingSpeed = 500;
        }
        
        setTimeout(type, typingSpeed);
    }
    
    // Start typing
    setTimeout(type, 1000);
}

// ===== NAVIGATION =====
function initializeNavigation() {
    // Mobile menu toggle
    DOM.mobileMenuBtn.addEventListener('click', () => {
        AppState.isMobileMenuOpen = !AppState.isMobileMenuOpen;
        DOM.navMenu.classList.toggle('active', AppState.isMobileMenuOpen);
        
        // Update hamburger icon
        const icon = DOM.mobileMenuBtn.querySelector('i');
        icon.className = AppState.isMobileMenuOpen ? 'fas fa-times' : 'fas fa-bars';
    });
    
    // Close mobile menu when clicking outside
    document.addEventListener('click', (e) => {
        if (AppState.isMobileMenuOpen && 
            !DOM.navMenu.contains(e.target) && 
            !DOM.mobileMenuBtn.contains(e.target)) {
            closeMobileMenu();
        }
    });
    
    // Close mobile menu on link click
    DOM.navLinks.forEach(link => {
        link.addEventListener('click', closeMobileMenu);
    });
}

function closeMobileMenu() {
    AppState.isMobileMenuOpen = false;
    DOM.navMenu.classList.remove('active');
    const icon = DOM.mobileMenuBtn.querySelector('i');
    icon.className = 'fas fa-bars';
}

function initializeScrollSpy() {
    const sections = document.querySelectorAll('section[id]');
    const navLinks = document.querySelectorAll('.nav-link');
    
    function updateActiveLink() {
        let scrollY = window.pageYOffset;
        
        sections.forEach(section => {
            const sectionHeight = section.offsetHeight;
            const sectionTop = section.offsetTop - 100;
            const sectionId = section.getAttribute('id');
            
            if (scrollY > sectionTop && scrollY <= sectionTop + sectionHeight) {
                navLinks.forEach(link => {
                    link.classList.remove('active');
                    if (link.getAttribute('href') === `#${sectionId}`) {
                        link.classList.add('active');
                    }
                });
            }
        });
    }
    
    window.addEventListener('scroll', updateActiveLink);
    updateActiveLink(); // Initial call
}

function initializeBackToTop() {
    window.addEventListener('scroll', () => {
        if (window.pageYOffset > 300) {
            DOM.backToTop.classList.add('visible');
        } else {
            DOM.backToTop.classList.remove('visible');
        }
    });
    
    DOM.backToTop.addEventListener('click', () => {
        window.scrollTo({
            top: 0,
            behavior: 'smooth'
        });
    });
}

// ===== PARTICLES BACKGROUND =====
function initializeParticles() {
    if (typeof particlesJS === 'undefined') {
        console.warn('Particles.js not loaded');
        return;
    }
    
    particlesJS('particles-js', {
        particles: {
            number: {
                value: 80,
                density: {
                    enable: true,
                    value_area: 800
                }
            },
            color: {
                value: "#00d9ff"
            },
            shape: {
                type: "circle"
            },
            opacity: {
                value: 0.5,
                random: true
            },
            size: {
                value: 3,
                random: true
            },
            line_linked: {
                enable: true,
                distance: 150,
                color: "#00d9ff",
                opacity: 0.2,
                width: 1
            },
            move: {
                enable: true,
                speed: 2,
                direction: "none",
                random: true,
                straight: false,
                out_mode: "out",
                bounce: false
            }
        },
        interactivity: {
            detect_on: "canvas",
            events: {
                onhover: {
                    enable: true,
                    mode: "repulse"
                },
                onclick: {
                    enable: true,
                    mode: "push"
                }
            }
        },
        retina_detect: true
    });
}

// ===== AOS ANIMATIONS =====
function initializeAOS() {
    if (typeof AOS === 'undefined') {
        console.warn('AOS not loaded');
        return;
    }
    
    AOS.init({
        duration: 1000,
        once: true,
        offset: 100,
        easing: 'ease-out-cubic'
    });
}

// ===== DAILY CODING TRACKER =====
function initializeDailyCodingTracker() {
    // Load saved data
    loadTrackerData();
    
    // Event listeners
    DOM.addTaskBtn.addEventListener('click', addTask);
    DOM.taskInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') addTask();
    });
    
    DOM.markCompleteBtn.addEventListener('click', markTodayComplete);
    DOM.historyRange?.addEventListener('change', loadHistory);
    DOM.exportDataBtn?.addEventListener('click', exportTrackerData);
    
    // Quick task buttons
    DOM.quickTaskBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            DOM.taskInput.value = btn.dataset.task;
            DOM.taskInput.focus();
        });
    });
    
    // Task list interactions
    DOM.tasksList.addEventListener('click', handleTaskListClick);
    
    // Auto-save
    if (CONFIG.TRACKER.autoSave) {
        setInterval(saveTrackerData, 30000); // Save every 30 seconds
    }
    
    // Initialize with demo data if needed
    if (CONFIG.TRACKER.demoMode && AppState.trackerData.tasks.length === 0) {
        loadDemoData();
    }
    
    updateTrackerUI();
}

function loadTrackerData() {
    try {
        const saved = localStorage.getItem(CONFIG.TRACKER.storageKey);
        if (saved) {
            AppState.trackerData = JSON.parse(saved);
        }
    } catch (error) {
        console.error('Error loading tracker data:', error);
    }
}

function saveTrackerData() {
    try {
        localStorage.setItem(CONFIG.TRACKER.storageKey, JSON.stringify(AppState.trackerData));
    } catch (error) {
        console.error('Error saving tracker data:', error);
    }
}

function loadDemoData() {
    const today = new Date().toISOString().split('T')[0];
    const yesterday = new Date(Date.now() - 86400000).toISOString().split('T')[0];
    
    AppState.trackerData = {
        tasks: [
            {
                id: 1,
                description: 'Complete Flask API endpoints',
                date: today,
                completed: true,
                createdAt: new Date().toISOString()
            },
            {
                id: 2,
                description: 'Solve 5 DSA problems',
                date: today,
                completed: false,
                createdAt: new Date().toISOString()
            },
            {
                id: 3,
                description: 'Learn about Docker containers',
                date: yesterday,
                completed: true,
                createdAt: new Date(Date.now() - 86400000).toISOString()
            }
        ],
        streak: 7,
        history: [
            { date: today, completed: true, tasks: 2 },
            { date: yesterday, completed: true, tasks: 1 }
        ]
    };
    
    saveTrackerData();
    updateTrackerUI();
}

async function addTask() {
    const description = DOM.taskInput.value.trim();
    
    if (!description) {
        showToast('Please enter a task description', 'error');
        return;
    }
    
    const task = {
        id: Date.now(),
        description: description,
        date: new Date().toISOString().split('T')[0],
        completed: false,
        createdAt: new Date().toISOString()
    };
    
    try {
        if (CONFIG.TRACKER.demoMode) {
            // Local storage mode
            AppState.trackerData.tasks.push(task);
            saveTrackerData();
            showToast('Task added successfully!');
        } else {
            // Backend mode
            const response = await fetch(`${CONFIG.API_BASE_URL}/tasks`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(task)
            });
            
            if (!response.ok) throw new Error('Failed to add task');
            
            const savedTask = await response.json();
            AppState.trackerData.tasks.push(savedTask);
            showToast('Task added successfully!');
        }
        
        DOM.taskInput.value = '';
        updateTrackerUI();
    } catch (error) {
        console.error('Error adding task:', error);
        showToast('Failed to add task', 'error');
    }
}

function handleTaskListClick(e) {
    const target = e.target;
    
    // Complete task
    if (target.closest('.task-checkbox input[type="checkbox"]')) {
        const checkbox = target.closest('.task-checkbox input[type="checkbox"]');
        const taskId = parseInt(checkbox.id.replace('task', ''));
        toggleTaskComplete(taskId, checkbox.checked);
    }
    
    // Edit task
    if (target.closest('.edit-btn')) {
        const taskItem = target.closest('.task-item');
        const taskId = parseInt(taskItem.querySelector('input[type="checkbox"]').id.replace('task', ''));
        editTask(taskId);
    }
    
    // Delete task
    if (target.closest('.delete-btn')) {
        const taskItem = target.closest('.task-item');
        const taskId = parseInt(taskItem.querySelector('input[type="checkbox"]').id.replace('task', ''));
        deleteTask(taskId);
    }
}

async function toggleTaskComplete(taskId, completed) {
    try {
        if (CONFIG.TRACKER.demoMode) {
            // Local storage mode
            const task = AppState.trackerData.tasks.find(t => t.id === taskId);
            if (task) task.completed = completed;
            saveTrackerData();
        } else {
            // Backend mode
            const response = await fetch(`${CONFIG.API_BASE_URL}/tasks/${taskId}/complete`, {
                method: 'PUT'
            });
            
            if (!response.ok) throw new Error('Failed to update task');
        }
        
        updateTrackerUI();
        showToast(`Task marked as ${completed ? 'completed' : 'incomplete'}`);
    } catch (error) {
        console.error('Error updating task:', error);
        showToast('Failed to update task', 'error');
    }
}

function editTask(taskId) {
    const task = AppState.trackerData.tasks.find(t => t.id === taskId);
    if (!task) return;
    
    const newDescription = prompt('Edit task description:', task.description);
    if (newDescription && newDescription.trim()) {
        task.description = newDescription.trim();
        saveTrackerData();
        updateTrackerUI();
        showToast('Task updated successfully!');
    }
}

async function deleteTask(taskId) {
    if (!confirm('Are you sure you want to delete this task?')) return;
    
    try {
        if (CONFIG.TRACKER.demoMode) {
            // Local storage mode
            AppState.trackerData.tasks = AppState.trackerData.tasks.filter(t => t.id !== taskId);
            saveTrackerData();
        } else {
            // Backend mode
            const response = await fetch(`${CONFIG.API_BASE_URL}/tasks/${taskId}`, {
                method: 'DELETE'
            });
            
            if (!response.ok) throw new Error('Failed to delete task');
        }
        
        updateTrackerUI();
        showToast('Task deleted successfully!');
    } catch (error) {
        console.error('Error deleting task:', error);
        showToast('Failed to delete task', 'error');
    }
}

async function markTodayComplete() {
    const today = new Date().toISOString().split('T')[0];
    const todayTasks = AppState.trackerData.tasks.filter(t => t.date === today);
    
    if (todayTasks.length === 0) {
        showToast('No tasks to mark complete', 'error');
        return;
    }
    
    try {
        for (const task of todayTasks) {
            if (!task.completed) {
                await toggleTaskComplete(task.id, true);
            }
        }
        
        // Update streak
        updateStreak();
        showToast('All tasks marked as complete!');
    } catch (error) {
        console.error('Error completing tasks:', error);
        showToast('Failed to complete tasks', 'error');
    }
}

function updateStreak() {
    const today = new Date().toISOString().split('T')[0];
    const todayTasks = AppState.trackerData.tasks.filter(t => t.date === today);
    const hasCompletedToday = todayTasks.some(t => t.completed);
    
    if (hasCompletedToday) {
        AppState.trackerData.streak += 1;
    } else {
        AppState.trackerData.streak = 0;
    }
    
    saveTrackerData();
    updateTrackerUI();
}

function loadHistory() {
    const days = parseInt(DOM.historyRange?.value || 7);
    const endDate = new Date();
    const startDate = new Date(Date.now() - days * 86400000);
    
    // Generate date range
    const dateArray = [];
    for (let d = new Date(startDate); d <= endDate; d.setDate(d.getDate() + 1)) {
        const dateStr = d.toISOString().split('T')[0];
        const tasksForDate = AppState.trackerData.tasks.filter(t => t.date === dateStr);
        
        dateArray.push({
            date: dateStr,
            completed: tasksForDate.some(t => t.completed),
            tasks: tasksForDate.length
        });
    }
    
    renderHistory(dateArray.reverse());
}

function renderHistory(history) {
    if (!DOM.historyList) return;
    
    if (history.length === 0) {
        DOM.historyList.innerHTML = '<div class="empty-history">No activity yet</div>';
        return;
    }
    
    DOM.historyList.innerHTML = history.map(item => `
        <div class="history-item">
            <div class="history-date">${formatDate(item.date)}</div>
            <div class="history-content">
                <div class="history-task">${item.tasks} task${item.tasks !== 1 ? 's' : ''}</div>
                <div class="history-time">${getRelativeTime(item.date)}</div>
            </div>
            <div class="history-status ${item.completed ? 'completed' : 'missed'}">
                <i class="fas fa-${item.completed ? 'check' : 'times'}"></i>
            </div>
        </div>
    `).join('');
}

function exportTrackerData() {
    const dataStr = JSON.stringify(AppState.trackerData, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    
    const exportFileDefaultName = `coding-tracker-${new Date().toISOString().split('T')[0]}.json`;
    
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', exportFileDefaultName);
    linkElement.click();
    
    showToast('Data exported successfully!');
}

function updateTrackerUI() {
    const today = new Date().toISOString().split('T')[0];
    const todayTasks = AppState.trackerData.tasks.filter(t => t.date === today);
    const completedToday = todayTasks.filter(t => t.completed).length;
    
    // Update stats
    document.getElementById('streak-count').textContent = `${AppState.trackerData.streak} days`;
    document.getElementById('tasks-count').textContent = todayTasks.length;
    document.getElementById('today-tasks-count').textContent = `${todayTasks.length} task${todayTasks.length !== 1 ? 's' : ''}`;
    
    // Calculate week count
    const weekAgo = new Date(Date.now() - 7 * 86400000).toISOString().split('T')[0];
    const weekTasks = AppState.trackerData.tasks.filter(t => t.date >= weekAgo);
    const activeDays = new Set(weekTasks.filter(t => t.completed).map(t => t.date)).size;
    document.getElementById('week-count').textContent = `${activeDays} days`;
    
    // Update tasks list
    renderTasks(todayTasks);
    
    // Update progress chart
    updateProgressChart();
    
    // Update history
    loadHistory();
}

function renderTasks(tasks) {
    if (!DOM.tasksList) return;
    
    if (tasks.length === 0) {
        DOM.tasksList.innerHTML = `
            <div class="empty-tasks">
                <i class="fas fa-tasks"></i>
                <p>No tasks for today. Add one above!</p>
            </div>
        `;
        return;
    }
    
    DOM.tasksList.innerHTML = tasks.map((task, index) => `
        <div class="task-item ${task.completed ? 'completed' : ''}">
            <div class="task-checkbox">
                <input type="checkbox" id="task${task.id}" ${task.completed ? 'checked' : ''}>
                <label for="task${task.id}"></label>
            </div>
            <div class="task-content">
                <div class="task-title">${task.description}</div>
                <div class="task-time">${getRelativeTime(task.createdAt)}</div>
            </div>
            <div class="task-actions">
                <button class="task-action-btn edit-btn" title="Edit task">
                    <i class="fas fa-edit"></i>
                </button>
                <button class="task-action-btn delete-btn" title="Delete task">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        </div>
    `).join('');
}

function updateProgressChart() {
    const chartBars = document.querySelectorAll('.chart-bar');
    if (!chartBars.length) return;
    
    // Generate random data for demo
    const weekData = Array.from({length: 7}, (_, i) => Math.floor(Math.random() * 50) + 50);
    
    chartBars.forEach((bar, index) => {
        const value = weekData[index];
        bar.style.height = `${value}%`;
        bar.setAttribute('data-value', value);
    });
}

// ===== PROJECT FILTER =====
function initializeProjectFilter() {
    const filterBtns = document.querySelectorAll('.filter-btn');
    const projectCards = document.querySelectorAll('.project-card');
    
    filterBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            // Update active button
            filterBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            const filter = btn.dataset.filter;
            
            // Filter projects
            projectCards.forEach(card => {
                if (filter === 'all' || card.dataset.category === filter) {
                    card.style.display = 'block';
                    setTimeout(() => {
                        card.style.opacity = '1';
                        card.style.transform = 'translateY(0)';
                    }, 10);
                } else {
                    card.style.opacity = '0';
                    card.style.transform = 'translateY(20px)';
                    setTimeout(() => {
                        card.style.display = 'none';
                    }, 300);
                }
            });
        });
    });
}

// ===== PROGRESS CHART =====
function initializeProgressChart() {
    // Already implemented in updateProgressChart
}

// ===== CONTACT FORM =====
function initializeContactForm() {
    if (!DOM.contactForm) return;
    
    DOM.contactForm.addEventListener('submit', handleContactSubmit);
}

async function handleContactSubmit(e) {
    e.preventDefault();
    
    if (AppState.contactForm.isSubmitting) return;
    
    // Get form data
    const formData = new FormData(DOM.contactForm);
    const data = {
        name: formData.get('name'),
        email: formData.get('email'),
        subject: formData.get('subject'),
        message: formData.get('message')
    };
    
    // Validation
    if (!data.name || !data.email || !data.message) {
        showFormStatus('Please fill in all required fields', 'error');
        return;
    }
    
    if (!isValidEmail(data.email)) {
        showFormStatus('Please enter a valid email address', 'error');
        return;
    }
    
    // Show loading state
    AppState.contactForm.isSubmitting = true;
    DOM.submitBtn.classList.add('loading');
    showFormStatus('Sending message...', 'info');
    
    try {
        if (CONFIG.EMAIL_SERVICE.enabled) {
            // Send to backend
            const response = await fetch(`${CONFIG.API_BASE_URL}${CONFIG.EMAIL_SERVICE.endpoint}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(data)
            });
            
            if (!response.ok) {
                throw new Error('Failed to send message');
            }
            
            const result = await response.json();
            
            if (result.success) {
                showFormStatus('Message sent successfully! I\'ll get back to you soon.', 'success');
                DOM.contactForm.reset();
                showToast('Message sent successfully!');
            } else {
                throw new Error(result.error || 'Failed to send message');
            }
        } else {
            // Demo mode - simulate success
            setTimeout(() => {
                showFormStatus('Message sent successfully! I\'ll get back to you soon.', 'success');
                DOM.contactForm.reset();
                showToast('Message sent successfully! (Demo Mode)');
                AppState.contactForm.isSubmitting = false;
                DOM.submitBtn.classList.remove('loading');
            }, 1500);
        }
    } catch (error) {
        console.error('Error sending message:', error);
        showFormStatus('Failed to send message. Please try again.', 'error');
    } finally {
        AppState.contactForm.isSubmitting = false;
        DOM.submitBtn.classList.remove('loading');
    }
}

function showFormStatus(message, type) {
    if (!DOM.formStatus) return;
    
    DOM.formStatus.textContent = message;
    DOM.formStatus.className = 'form-status';
    DOM.formStatus.classList.add(type);
    
    // Auto-hide success messages
    if (type === 'success') {
        setTimeout(() => {
            DOM.formStatus.style.display = 'none';
        }, 5000);
    }
}

function isValidEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

// ===== TOAST NOTIFICATIONS =====
function showToast(message, type = 'success') {
    if (!DOM.toast || !DOM.toastMessage) return;
    
    DOM.toastMessage.textContent = message;
    
    // Update icon based on type
    const icon = DOM.toast.querySelector('i');
    if (type === 'error') {
        icon.className = 'fas fa-exclamation-circle';
        icon.style.color = 'var(--danger-color)';
    } else if (type === 'warning') {
        icon.className = 'fas fa-exclamation-triangle';
        icon.style.color = 'var(--warning-color)';
    } else {
        icon.className = 'fas fa-check-circle';
        icon.style.color = 'var(--success-color)';
    }
    
    DOM.toast.classList.add('show');
    
    // Auto-hide
    setTimeout(() => {
        DOM.toast.classList.remove('show');
    }, 3000);
}

// ===== UTILITY FUNCTIONS =====
function formatDate(dateString) {
    const date = new Date(dateString);
    const today = new Date();
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);
    
    if (date.toDateString() === today.toDateString()) {
        return 'Today';
    } else if (date.toDateString() === yesterday.toDateString()) {
        return 'Yesterday';
    } else {
        return date.toLocaleDateString('en-US', { 
            weekday: 'short', 
            month: 'short', 
            day: 'numeric' 
        });
    }
}

function getRelativeTime(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const diffMs = now - date;
    const diffMins = Math.floor(diffMs / 60000);
    const diffHours = Math.floor(diffMs / 3600000);
    const diffDays = Math.floor(diffMs / 86400000);
    
    if (diffMins < 1) {
        return 'Just now';
    } else if (diffMins < 60) {
        return `${diffMins} minute${diffMins !== 1 ? 's' : ''} ago`;
    } else if (diffHours < 24) {
        return `${diffHours} hour${diffHours !== 1 ? 's' : ''} ago`;
    } else if (diffDays < 7) {
        return `${diffDays} day${diffDays !== 1 ? 's' : ''} ago`;
    } else {
        return date.toLocaleDateString();
    }
}

// ===== DATA LOADING =====
async function loadInitialData() {
    // Load any additional initial data here
    // For example, fetch projects from API, etc.
    
    // Simulate loading
    return new Promise(resolve => {
        setTimeout(resolve, 500);
    });
}

// ===== ERROR HANDLING =====
window.addEventListener('error', function(e) {
    console.error('Global error:', e.error);
    showToast('An error occurred. Please refresh the page.', 'error');
});

window.addEventListener('unhandledrejection', function(e) {
    console.error('Unhandled promise rejection:', e.reason);
    showToast('An error occurred. Please try again.', 'error');
});