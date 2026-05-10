function updateDateTime() {
    const now = new Date();
    const dateTimeElement = document.getElementById('currentDate');

    const days = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
    const months = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

    const day = days[now.getDay()];
    const date = now.getDate();
    const month = months[now.getMonth()];
    const year = now.getFullYear();

    let hours = now.getHours();
    let minutes = now.getMinutes();
    let seconds = now.getSeconds();
    const ampm = hours >= 12 ? 'PM' : 'AM';

    hours = hours % 12;
    hours = hours ? hours : 12;
    minutes = minutes < 10 ? '0' + minutes : minutes;
    seconds = seconds < 10 ? '0' + seconds : seconds;

    const timeString = `${hours}:${minutes}:${seconds} ${ampm}`;
    const dateString = `${day}, ${date} ${month} ${year}`;

    dateTimeElement.innerHTML = `
        <span class="time">${timeString}</span>
        <span class="date">${dateString}</span>
    `;
}

function weatherIconFor(condition) {
    const iconMap = {
        clear: 'fa-sun',
        clouds: 'fa-cloud',
        rain: 'fa-cloud-rain',
        drizzle: 'fa-cloud-sun-rain',
        thunderstorm: 'fa-bolt',
        snow: 'fa-snowflake',
        mist: 'fa-smog'
    };

    return iconMap[condition] || 'fa-cloud';
}

async function searchWeather() {
    const cityInput = document.getElementById('cityInput');
    const city = cityInput.value.trim();
    if (!city) {
        alert('Please enter a city name.');
        return;
    }

    try {
        const response = await fetch(`/api/weather?city=${encodeURIComponent(city)}`);
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.error || 'Failed to fetch weather data.');
        }

        document.getElementById('cityName').textContent = `${data.city}, ${data.country}`;
        document.getElementById('temperature').textContent = `${Math.round(data.temperature_c)}\u00B0C`;
        document.getElementById('description').textContent = data.description;
        document.getElementById('humidity').textContent = `${data.humidity}%`;
        document.getElementById('windSpeed').textContent = `${data.wind_speed_mps} m/s`;
        document.getElementById('pressure').textContent = `${data.pressure_hpa} hPa`;
        document.getElementById('visibility').textContent = `${data.visibility_km} km`;
        document.getElementById('weatherIcon').className = `fas ${weatherIconFor(String(data.condition).toLowerCase())}`;
        document.getElementById('weatherResult').style.display = 'block';
    } catch (error) {
        console.error('Weather error:', error);
        alert(error.message || 'Failed to fetch weather data.');
    }
}

document.getElementById('cityInput').addEventListener('keypress', function(event) {
    if (event.key === 'Enter') {
        searchWeather();
    }
});

window.addEventListener('online', () => {
    console.log('Network connection restored');
});

window.addEventListener('offline', () => {
    console.log('Network connection lost');
});

document.addEventListener('DOMContentLoaded', () => {
    updateDateTime();
    setInterval(updateDateTime, 1000);
});
