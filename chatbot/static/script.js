// ==========================================
// ELEMENTS
// ==========================================

const chatBox = document.getElementById("chatBox");
const input = document.getElementById("message");
const sendBtn = document.getElementById("sendBtn");
const typing = document.getElementById("typing");


// ==========================================
// AUTO SCROLL
// ==========================================

function scrollBottom(){

    chatBox.scrollTop = chatBox.scrollHeight;

}


// ==========================================
// AUTO RESIZE TEXTAREA
// ==========================================

input.addEventListener("input", () => {

    input.style.height = "auto";

    input.style.height = input.scrollHeight + "px";

});


// ==========================================
// CREATE USER MESSAGE
// ==========================================

function addUserMessage(message){

    chatBox.innerHTML += `

    <div class="user-message">

        <div class="bubble">

            ${message}

        </div>

        <div class="avatar">

            👤

        </div>

    </div>

    `;

    scrollBottom();

}


// ==========================================
// CREATE BOT MESSAGE
// ==========================================

function addBotMessage(message){

    chatBox.innerHTML += `

    <div class="bot-message">

        <div class="avatar">

            🤖

        </div>

        <div class="bubble">

            ${marked.parse(message)}

        </div>

    </div>

    `;

    scrollBottom();

}


// ==========================================
// SHOW TYPING
// ==========================================

function showTyping(){

    typing.classList.remove("hidden");

    scrollBottom();

}


// ==========================================
// HIDE TYPING
// ==========================================

function hideTyping(){

    typing.classList.add("hidden");

}


// ==========================================
// SEND MESSAGE
// ==========================================

async function sendMessage(){

    const message = input.value.trim();

    if(message==="") return;

    addUserMessage(message);

    input.value="";

    input.style.height="55px";

    sendBtn.disabled=true;

    showTyping();

    try{

        const response = await fetch("/chat",{

            method:"POST",

            headers:{

                "Content-Type":"application/json"

            },

            body:JSON.stringify({

                message:message

            })

        });

        const data = await response.json();

        hideTyping();

        if(data.status==="success"){

            addBotMessage(data.answer);

        }

        else{

            addBotMessage("❌ " + data.message);

        }

    }

    catch(error){

        hideTyping();

        addBotMessage("⚠️ Unable to connect to the server.");

        console.error(error);

    }

    sendBtn.disabled=false;

    input.focus();

}


// ==========================================
// BUTTON CLICK
// ==========================================

sendBtn.addEventListener("click",sendMessage);


// ==========================================
// PRESS ENTER
// ==========================================

input.addEventListener("keydown",function(e){

    if(e.key==="Enter" && !e.shiftKey){

        e.preventDefault();

        sendMessage();

    }

});


// ==========================================
// PAGE LOAD
// ==========================================

window.onload=function(){

    input.focus();

}
// ==========================================
// TYPEWRITER EFFECT
// ==========================================

async function typeWriter(element, text, speed = 8) {

    element.innerHTML = "";

    let i = 0;

    while (i < text.length) {

        element.innerHTML += text.charAt(i);

        i++;

        scrollBottom();

        await new Promise(resolve => setTimeout(resolve, speed));

    }

}


// ==========================================
// COPY RESPONSE
// ==========================================

function copyText(button) {

    const bubble = button.parentElement;

    const text = bubble.querySelector(".message-content").innerText;

    navigator.clipboard.writeText(text);

    button.innerHTML = "✅ Copied";

    setTimeout(() => {

        button.innerHTML = "📋 Copy";

    }, 1500);

}


// ==========================================
// BOT MESSAGE (Advanced)
// ==========================================

async function addBotMessageAdvanced(answer, sources = [], responseTime = "") {

    const wrapper = document.createElement("div");

    wrapper.className = "bot-message";

    wrapper.innerHTML = `

        <div class="avatar">

            🤖

        </div>

        <div class="bubble">

            <div class="message-content"></div>

            <button class="copy-btn">

                📋 Copy

            </button>

            <div class="response-time"></div>

            <div class="sources"></div>

        </div>

    `;

    chatBox.appendChild(wrapper);

    scrollBottom();

    const messageContent = wrapper.querySelector(".message-content");

    await typeWriter(messageContent, answer);

    messageContent.innerHTML = marked.parse(answer);

    const copyButton = wrapper.querySelector(".copy-btn");

    copyButton.onclick = function () {

        copyText(copyButton);

    };

    const timeBox = wrapper.querySelector(".response-time");

    if (responseTime !== "") {

        timeBox.innerHTML =
            "⏱ Response Time : " + responseTime + " sec";

    }

    const sourceBox = wrapper.querySelector(".sources");

    if (sources.length > 0) {

        let html = "<strong>📄 Sources</strong><br><br>";

        sources.forEach(source => {

            html += `

                <div>

                    <b>Page ${source.page}</b>

                </div>

            `;

        });

        sourceBox.innerHTML = html;

    }

    scrollBottom();

}


// ==========================================
// REPLACE OLD BOT FUNCTION
// ==========================================

async function handleBotResponse(data){

    if(data.status==="success"){

        await addBotMessageAdvanced(

            data.answer,

            data.sources,

            data.response_time

        );

    }

    else{

        addBotMessage("❌ " + data.message);

    }

}