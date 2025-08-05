import os
import requests
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager

THU_MUC_LUU_TRU = "BaoCaoTaiChinh_CafeF"
os.makedirs(THU_MUC_LUU_TRU, exist_ok=True)


def download_file(session, url, ten_file):
    """Hàm phụ trách tải và lưu một file từ URL."""
    try:
        print(f"   -> Bắt đầu tải: {ten_file}")
        response = session.get(url, stream=True, headers={'User-Agent': 'Mozilla/5.0'})
        response.raise_for_status()

        # Kiểm tra xem có phải file PDF không
        content_type = response.headers.get('Content-Type', '').lower()
        if 'application/pdf' not in content_type:
            print(f"      CẢNH BÁO: URL không trả về file PDF. Content-Type: {content_type}. Bỏ qua file này.")
            return False

        # Tạo đường dẫn lưu file
        duong_dan_day_du = os.path.join(THU_MUC_LUU_TRU, ten_file)
        
        # Kiểm tra xem file đã tồn tại chưa để tránh tải lại
        if os.path.exists(duong_dan_day_du):
            print(f"      File '{ten_file}' đã tồn tại. Bỏ qua.")
            return True

        with open(duong_dan_day_du, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        print(f"   -> Tải thành công và lưu tại: {duong_dan_day_du}")
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"      LỖI khi tải file: {e}")
        return False


def tai_toan_bo_tai_lieu(url_trang_web):
    """
    Tự động hóa việc tải tất cả tài liệu trên nhiều trang.
    """
    driver = None
    try:
        print("Đang khởi tạo trình duyệt...")
        driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()))
        driver.get(url_trang_web)
        
        page_number = 1
        
        # Vòng lặp chính để xử lý các trang
        while True:
            print(f"\n==========================================")
            print(f"===== ĐANG XỬ LÝ TRANG SỐ: {page_number} =====")
            print(f"==========================================")

            # Đợi cho các thẻ <a> của tài liệu trên trang hiện tại xuất hiện
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "a[id^='aBCPT_']"))
                )
                time.sleep(2) # Đợi thêm một chút để trang ổn định hoàn toàn
            except TimeoutException:
                print("Không tìm thấy tài liệu nào trên trang này. Kết thúc.")
                break

            # Tìm TẤT CẢ các thẻ <a> chứa tài liệu trên trang hiện tại
            danh_sach_the_a = driver.find_elements(By.CSS_SELECTOR, "a[id^='aBCPT_']")
            print(f"Tìm thấy {len(danh_sach_the_a)} tài liệu trên trang {page_number}.")
            
            # Lấy trước ID và onclick để tránh lỗi Stale Element
            danh_sach_tai_lieu = []
            for the_a in danh_sach_the_a:
                try:
                    doc_id = the_a.get_attribute('id')
                    onclick_attr = the_a.get_attribute('onclick')
                    # Trích xuất tên file từ hàm onclick
                    ten_file = onclick_attr.split("'")[1]
                    danh_sach_tai_lieu.append({'id': doc_id, 'ten_file': ten_file})
                except (IndexError, AttributeError):
                    print("Cảnh báo: Không thể trích xuất thông tin từ thẻ:", the_a.get_attribute('outerHTML'))
                    continue

            # Vòng lặp qua từng tài liệu trên trang hiện tại
            for i, tai_lieu in enumerate(danh_sach_tai_lieu):
                print(f"\nĐang xử lý tài liệu {i+1}/{len(danh_sach_tai_lieu)}: {tai_lieu['ten_file']}")

                # Kiểm tra nếu file đã tồn tại thì bỏ qua luôn
                duong_dan_file = os.path.join(THU_MUC_LUU_TRU, tai_lieu['ten_file'])
                if os.path.exists(duong_dan_file):
                    print(f"   -> File đã tồn tại. Bỏ qua.")
                    continue
                
                # Tìm lại phần tử bằng ID ngay trước khi click
                try:
                    main_window = driver.current_window_handle
                    so_tab_hien_tai = len(driver.window_handles)

                    element_to_click = WebDriverWait(driver, 10).until(
                        EC.element_to_be_clickable((By.ID, tai_lieu['id']))
                    )
                    element_to_click.click()
                    
                    # Chờ tab mới mở ra
                    WebDriverWait(driver, 10).until(EC.number_of_windows_to_be(so_tab_hien_tai + 1))
                    
                    # Chuyển sang tab mới và tải file
                    new_tab = [window for window in driver.window_handles if window != main_window][0]
                    driver.switch_to.window(new_tab)
                    try:
                        # Đợi tối đa 10 giây cho đến khi URL của tab hiện tại chứa chuỗi '.pdf'
                        WebDriverWait(driver, 10).until(
                            EC.url_contains('.pdf')
                        )
                        # Sau khi đợi thành công, URL chắc chắn đã đúng
                        url_tai_lieu = driver.current_url
                        print(f"   -> URL PDF đã ổn định: {url_tai_lieu}")

                    except TimeoutException:
                        # Nếu sau 10 giây mà URL vẫn không chứa '.pdf', có thể có lỗi
                        print(f"      CẢNH BÁO: Không thể lấy được URL PDF sau khi mở tab mới. URL hiện tại là: {driver.current_url}. Bỏ qua file này.")
                        # Đóng tab lỗi và quay về tab chính
                        driver.close()
                        driver.switch_to.window(main_window)
                        continue # Chuyển sang xử lý tài liệu tiếp theo
                    
                    url_tai_lieu = driver.current_url
                    
                    # Lấy session của trình duyệt để tải
                    selenium_cookies = driver.get_cookies()
                    session = requests.Session()
                    for cookie in selenium_cookies:
                        session.cookies.set(cookie['name'], cookie['value'])
                    
                    download_file(session, url_tai_lieu, tai_lieu['ten_file'])
                    
                    # Đóng tab mới và quay về tab chính
                    driver.close()
                    driver.switch_to.window(main_window)
                    time.sleep(1) # Đợi một chút để ổn định
                    
                except Exception as e:
                    print(f"   LỖI khi xử lý tài liệu '{tai_lieu['ten_file']}': {e}")
                    # Nếu có lỗi, đảm bảo quay về tab chính
                    if len(driver.window_handles) > 1:
                        driver.switch_to.window(driver.window_handles[0])


            # --- Chuyển sang trang tiếp theo ---
            next_page_number = page_number + 1
            print(f"\nĐã xử lý xong trang {page_number}. Đang tìm nút trang {next_page_number}...")

            try:
                # Tìm nút của trang tiếp theo dựa trên thuộc tính 'value'
                next_page_button = driver.find_element(By.XPATH, f"//input[@class='btn_Search_Normal' and @value='{next_page_number}']")
                
                print(f"Tìm thấy nút trang {next_page_number}. Đang nhấp...")
                next_page_button.click()
                page_number += 1
                
            except NoSuchElementException:
                # Nếu không tìm thấy nút, nghĩa là đã ở trang cuối cùng
                print("Không tìm thấy nút trang tiếp theo. Đã hoàn tất tất cả các trang.")
                break # Thoát khỏi vòng lặp while

    except Exception as e:
        import traceback
        print(f"\nĐã xảy ra một lỗi không mong muốn trong quá trình chạy: {e}")
        traceback.print_exc()

    finally:
        if driver:
            print("\nHoàn tất. Đóng trình duyệt.")
            driver.quit()

if __name__ == "__main__":
    url_muc_tieu = "https://cafef.vn/du-lieu/phan-tich-bao-cao.chn"
    tai_toan_bo_tai_lieu(url_muc_tieu)