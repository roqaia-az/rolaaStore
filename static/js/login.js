// login.js
//function togglePassword(){
    //const p = document.getElementById('passwordInput');
    //if(!p) return;
  //  p.type = p.type === 'password' ? 'text' : 'password';
//}

function togglePassword() {
    console.log("TOGGLE CLICKED");  // debug

    const p = document.getElementById('passwordInput');
    const openEye = document.getElementById('eye-open');
    const closedEye = document.getElementById('eye-closed');

    if (p.type === "password") {
        console.log("SWITCH → TEXT");
        p.type = "text";
        openEye.style.display = "inline";
        closedEye.style.display = "none";
    } else {
        console.log("SWITCH → PASSWORD");
        p.type = "password";
        openEye.style.display = "none";
        closedEye.style.display = "inline";
    }
}
