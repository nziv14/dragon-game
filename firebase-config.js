// The Firebase project of the game (not secret: it only names the project; the rules in firestore.rules protect the data).
export const firebaseConfig = {
  apiKey: "AIzaSyCmQvWaNeNHebetcF4XbeXlDoh_hnTKuqk",
  authDomain: "dragon-game-1zsys.firebaseapp.com",
  projectId: "dragon-game-1zsys",
  storageBucket: "dragon-game-1zsys.firebasestorage.app",
  messagingSenderId: "1054824730354",
  appId: "1:1054824730354:web:1ae8c27830e3d88c98ca6b",
};

// The only account that gets admin rights (after its email is verified). Must match firestore.rules.
export const ADMIN_EMAIL = "noam34ziv@gmail.com";
