const SITE_NAME = "PicFinder";
const CONTACT_EMAIL = "ashishkushwaha802211@gmail.com"; 
const CONTACT_PHONE = "9608685390"; 
const CONTACT_ADDRESS_LINE_1 = "B.P. Mandal College of Engineering, Madhepura";
const CONTACT_ADDRESS_LINE_2 = "BH-1, Room No. 21 - 852128";

function Footer() {
  const year = new Date().getFullYear();

  return (
    <>
      <section className="info" id="how-it-works">
        <h2>How it works</h2>
        <div className="info-grid">
          <div className="info-card">
            <span>1</span>
            <h3>Add your photo</h3>
            <p>Upload a clear photo of yourself from your device.</p>
          </div>
          <div className="info-card">
            <span>2</span>
            <h3>Take a live selfie</h3>
            <p>We check that your selfie and photo are the same person.</p>
          </div>
          <div className="info-card">
            <span>3</span>
            <h3>Find and download</h3>
            <p>See every event photo you appear in and download them all as a zip.</p>
          </div>
        </div>
      </section>

      <section className="info" id="privacy">
        <h2>Your privacy</h2>
        <p>
          Your photo and selfie are used only to check that they match and to find
          your photos. They are not saved. A short-lived verification is kept in
          memory for about 10 minutes and then removed.
        </p>
        <p>
          To make searches fast, we keep a numeric face fingerprint of each photo in
          a scanned folder (not the photos themselves). Zip files are prepared
          temporarily and removed after about 30 minutes. Please use only folders
          you are allowed to use.
        </p>
      </section>

      <footer className="site-footer" id="contact">
        <div className="footer-grid">
          <div>
            <h3>📸 {SITE_NAME}</h3>
            <p>Find your event memories instantly, with just a selfie.</p>
          </div>

          <div>
            <h4>Quick links</h4>
            <a href="#how-it-works">How it works</a>
            <a href="#privacy">Privacy</a>
            <a href="#contact">Contact us</a>
          </div>

          <div>
            <h4>Contact us</h4>
            <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>
            {CONTACT_PHONE && <a href={`tel:${CONTACT_PHONE}`}>{CONTACT_PHONE}</a>}
            {CONTACT_ADDRESS_LINE_1 && (
              <p className="footer-address">
                {CONTACT_ADDRESS_LINE_1}
                <br />
                {CONTACT_ADDRESS_LINE_2}
              </p>
            )}
          </div>
        </div>

        <div className="footer-bottom">
          <p>
            © {year} {SITE_NAME}. All rights reserved.
          </p>
        </div>
      </footer>
    </>
  );
}

export default Footer;